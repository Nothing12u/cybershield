import json
import time
from datetime import datetime
from typing import Optional, List
from fastapi import FastAPI, Depends, Security, HTTPException, status, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlmodel.ext.asyncio.session import AsyncSession

# Import modules from app
from app.database import init_db, get_db
from app.models import Transaction, Complaint, Message
from app.schemas import (
    TransactionCreate, ComplaintCreate, MessageCreate, UnifiedResponse,
    SuspectCreate, LocationLogCreate, EvidenceSearch
)
from sqlmodel import select
from app.engine import fraud_engine, phishing_engine, complaint_classifier, ip_to_coords, ip_to_telemetry

# CIST Module Imports
from fastapi import UploadFile, File
from app.models_investigation import Suspect, LocationLog, NetworkEdge, EvidenceEntity, OffenseHistory
from app.movement_engine import compute_movement_anomaly
from app.network_engine import get_suspect_network
from app.correlation_engine import correlate_evidence
from app.offender_model import recidivism_model
from app.cctv_engine import cctv_engine

# Initialize FastAPI App
app = FastAPI(
    title="CyberShield Fraud & Cybercrime Detection API",
    description="Asynchronous real-time fraud scoring and SIEM logging engine",
    version="1.0.0"
)

# Enable CORS for frontend Vite development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API Key Auth configuration
API_KEY = "CYBERSHIELD_SECRET_KEY"

async def authenticate_key(header_key: Optional[str] = Security(status.HTTP_401_UNAUTHORIZED)):
    # Handled by dependency injection directly using header key
    pass

from fastapi.security.api_key import APIKeyHeader, APIKeyQuery

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
api_key_query = APIKeyQuery(name="api_key", auto_error=False)

async def get_api_key(
    header_key: Optional[str] = Depends(api_key_header),
    query_key: Optional[str] = Depends(api_key_query)
) -> str:
    if header_key == API_KEY or query_key == API_KEY:
        return API_KEY
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Access Denied: Invalid or missing API Key"
    )

# Structured JSON Logger to stdout
def log_event(event_type: str, user_id: str, risk_score: float, risk_level: str, latency_ms: float):
    log_payload = {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "event_type": event_type,
        "user_id": user_id,
        "risk_score": round(risk_score, 4),
        "risk_level": risk_level,
        "latency_ms": round(latency_ms, 2)
    }
    print(json.dumps(log_payload), flush=True)

# Global Request Validation Exception Handler
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc: RequestValidationError):
    errors = []
    for err in exc.errors():
        loc = " -> ".join(str(x) for x in err.get("loc", []))
        msg = err.get("msg", "Validation error")
        errors.append(f"{loc}: {msg}")
        
    log_event(
        event_type="error",
        user_id="N/A",
        risk_score=0.0,
        risk_level="N/A",
        latency_ms=0.0
    )
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "detail": "Schema validation failed",
            "errors": errors
        }
    )

# WebSocket Connection Manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast_alert(self, alert_data: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(alert_data)
            except Exception:
                # Connection might have died, let's ignore it (will be pruned on disconnect)
                pass

manager = ConnectionManager()

# Initialize DB on Startup
@app.on_event("startup")
async def on_startup():
    await init_db()

async def register_suspect_if_new(user_id: str, lat: float, lon: float, db: AsyncSession):
    if not user_id or user_id == "N/A":
        return
    # Check if suspect exists in Suspect table
    stmt = select(Suspect).where(Suspect.id == user_id)
    res = await db.execute(stmt)
    exists = res.scalars().first()
    if not exists:
        # Create new Suspect
        new_s = Suspect(
            id=user_id,
            name=user_id,
            alias="Incident POI",
            status="Active"
        )
        db.add(new_s)
    
    # Log location for geographic tracking
    new_loc = LocationLog(
        suspect_id=user_id,
        latitude=lat,
        longitude=lon,
        source="CCTV Match" if "Surveillance" in str(user_id) else "IP Geolocation"
    )
    db.add(new_loc)
    await db.commit()

# ----------------------------------------------------
# 1. Evaluate Transaction
# ----------------------------------------------------
@app.post("/transaction", response_model=UnifiedResponse, dependencies=[Depends(get_api_key)])
async def evaluate_transaction(
    payload: TransactionCreate,
    db: AsyncSession = Depends(get_db)
):
    start_time = time.time()

    # Core Feature Engineering & ML Scoring
    risk_score, risk_level, reasons, confidence = fraud_engine.score_transaction(
        user_id=payload.user_id,
        amount=payload.amount,
        ip_address=payload.ip_address
    )

    evidences = []
    
    # Geolocate IP and check proxy/hosting dynamics
    lat, lon, is_proxy, is_hosting = ip_to_telemetry(payload.ip_address)
    
    if is_proxy:
        evidences.append({
            "type": "VPN/Proxy Telemetry Connection",
            "severity": "High",
            "description": "Transaction IP resolved to an active VPN, proxy, or Tor exit node."
        })
        
    if is_hosting:
        evidences.append({
            "type": "Hosting Provider Datacenter",
            "severity": "Medium",
            "description": "Transaction IP belongs to a datacenter/hosting provider network instead of a residential ISP."
        })

    # Device Fingerprint Mismatch Check
    if payload.device_fingerprint:
        # Query last transaction for this user in DB
        prior_stmt = select(Transaction).where(Transaction.user_id == payload.user_id).order_by(Transaction.timestamp.desc())
        prior_res = await db.execute(prior_stmt)
        last_tx = prior_res.scalars().first()
        if last_tx and last_tx.device_fingerprint and last_tx.device_fingerprint != payload.device_fingerprint:
            evidences.append({
                "type": "Device Fingerprint Mismatch",
                "severity": "High",
                "description": f"Browser hardware signature changed from {last_tx.device_fingerprint} to {payload.device_fingerprint}."
            })
    
    # 1. Cross-Channel Evidence: Search messages and complaints matching IP or User ID
    val_like = f"%{payload.ip_address}%"
    msg_stmt = select(Message).where((Message.url == payload.ip_address) | (Message.content.like(val_like)))
    msg_res = await db.execute(msg_stmt)
    matching_msgs = msg_res.scalars().all()
    for m in matching_msgs:
        evidences.append({
            "type": "Phishing & Scam Indicator",
            "severity": m.risk_level,
            "description": f"IP matches reported phishing message (ID: {m.id[:8]}...) with risk {m.risk_level}."
        })
        
    comp_stmt = select(Complaint).where(Complaint.description.like(val_like))
    comp_res = await db.execute(comp_stmt)
    matching_comps = comp_res.scalars().all()
    for c in matching_comps:
        evidences.append({
            "type": "Cyber Complaint Linkage",
            "severity": c.risk_level,
            "description": f"IP matches active incident complaint (ID: {c.id[:8]}...) categorized as {c.classification}."
        })
        
    # 2. Suspect Network Linkage
    from app.models_investigation import NetworkEdge, Suspect
    net_stmt = select(NetworkEdge).where((NetworkEdge.suspect_id_a == payload.user_id) | (NetworkEdge.suspect_id_b == payload.user_id))
    net_res = await db.execute(net_stmt)
    edges = net_res.scalars().all()
    if edges:
        associates = []
        for e in edges:
            assoc_id = e.suspect_id_b if e.suspect_id_a == payload.user_id else e.suspect_id_a
            assoc_stmt = select(Suspect).where(Suspect.id == assoc_id)
            assoc_res = await db.execute(assoc_stmt)
            assoc = assoc_res.scalars().first()
            if assoc:
                associates.append(f"{assoc.name} ({e.relation_type})")
        if associates:
            evidences.append({
                "type": "Syndicate Association Linkage",
                "severity": "High",
                "description": f"User linked in suspect network to: {', '.join(associates)}."
            })
            
    # 3. Behavioral Recidivism Prior History
    from app.models_investigation import OffenseHistory
    off_stmt = select(OffenseHistory).where(OffenseHistory.suspect_id == payload.user_id)
    off_res = await db.execute(off_stmt)
    priors = off_res.scalars().all()
    if priors:
        from app.offender_model import recidivism_model
        recid_prob = recidivism_model.predict_probability(priors)
        evidences.append({
            "type": "Criminal Prior History",
            "severity": "Critical" if recid_prob > 0.70 else "Medium",
            "description": f"User has {len(priors)} prior offenses. Recidivism risk probability: {recid_prob*100:.1f}%."
        })
        
    # 4. Geolocation Telemetry Mismatch (GIS)
    from app.models_investigation import LocationLog
    loc_stmt = select(LocationLog).where(LocationLog.suspect_id == payload.user_id).order_by(LocationLog.timestamp.desc())
    loc_res = await db.execute(loc_stmt)
    latest_loc = loc_res.scalars().first()
    if latest_loc:
        from app.engine import haversine_distance
        dist = haversine_distance(latest_loc.latitude, latest_loc.longitude, lat, lon)
        if dist > 150.0:
            evidences.append({
                "type": "Geographic Telemetry Mismatch",
                "severity": "Critical" if dist > 1000.0 else "High",
                "description": f"Physical GPS location log places user {dist:.1f} km away from IP-resolved location."
            })

    # Merge cross-channel evidence into reasons and risk scores
    for ev in evidences:
        if ev["severity"] in ["High", "Critical"]:
            reasons.append(f"Correlated Proof: {ev['type']} ({ev['description']})")
            risk_score = max(risk_score, 0.95 if ev["severity"] == "Critical" else 0.85)
            risk_level = "Critical" if risk_score >= 0.85 else "High"

    # Save transaction record in DB
    db_tx = Transaction(
        user_id=payload.user_id,
        amount=payload.amount,
        ip_address=payload.ip_address,
        device_fingerprint=payload.device_fingerprint,
        risk_score=risk_score,
        risk_level=risk_level,
        reasons=json.dumps(reasons),
        confidence=confidence
    )
    db.add(db_tx)
    await db.commit()
    await db.refresh(db_tx)

    latency_ms = (time.time() - start_time) * 1000

    # Log structured event
    log_event(
        event_type="transaction",
        user_id=payload.user_id,
        risk_score=risk_score,
        risk_level=risk_level,
        latency_ms=latency_ms
    )
    
    response_data = UnifiedResponse(
        event_id=db_tx.id,
        risk_score=risk_score,
        risk_level=risk_level,
        reasons=reasons,
        confidence=confidence,
        processed_at=db_tx.processed_at.isoformat() + "Z",
        latitude=lat,
        longitude=lon,
        ip_address=payload.ip_address,
        device_fingerprint=payload.device_fingerprint,
        is_proxy=is_proxy,
        evidences=evidences
    )
    
    # Broadcast if High or Critical
    if risk_level in ["High", "Critical"]:
        # Auto-register suspect
        await register_suspect_if_new(payload.user_id, lat, lon, db)
        # We must serialize using by_alias=True to follow output contract
        await manager.broadcast_alert(response_data.model_dump(by_alias=True))
        
    return response_data

# ----------------------------------------------------
# 2. Process Complaint
# ----------------------------------------------------
@app.post("/complaint", response_model=UnifiedResponse, dependencies=[Depends(get_api_key)])
async def process_complaint(
    payload: ComplaintCreate,
    db: AsyncSession = Depends(get_db)
):
    start_time = time.time()
    
    # NLP & Machine Learning Classification
    category, risk_score, urgency, reasons, confidence = complaint_classifier.classify_complaint(
        text=payload.description
    )
    
    # Query database to count historical complaints for this ID to verify threshold (> 5 required to register as crime)
    comp_count_stmt = select(Complaint).where(Complaint.user_id == payload.user_id)
    comp_count_res = await db.execute(comp_count_stmt)
    complaint_count = len(comp_count_res.scalars().all()) + 1  # Include the current report
    
    if complaint_count <= 5:
        category = "unverified_complaint"
        risk_score = 0.15
        urgency = "Low"
        reasons = [f"Unverified Source: Only {complaint_count}/5 complaints filed against user ID '{payload.user_id}' (threshold not met)"]
        confidence = 0.95
    else:
        reasons.append(f"Confirmed Incident: {complaint_count} complaints registered against user ID '{payload.user_id}' (threshold met)")
    
    # Save complaint in DB
    db_complaint = Complaint(
        user_id=payload.user_id,
        description=payload.description,
        classification=category,
        urgency=urgency,
        risk_score=risk_score,
        risk_level=urgency,  # maps directly
        reasons=json.dumps(reasons),
        confidence=confidence
    )
    db.add(db_complaint)
    await db.commit()
    await db.refresh(db_complaint)
    
    latency_ms = (time.time() - start_time) * 1000
    
    log_event(
        event_type="complaint",
        user_id=payload.user_id,
        risk_score=risk_score,
        risk_level=urgency,
        latency_ms=latency_ms
    )
    
    import hashlib
    h = int(hashlib.md5(db_complaint.id.encode()).hexdigest(), 16)
    lat = 37.75 + (h % 500) / 10000.0
    lon = -122.45 + ((h // 500) % 500) / 10000.0
    response_data = UnifiedResponse(
        event_id=db_complaint.id,
        risk_score=risk_score,
        risk_level=urgency,
        reasons=reasons,
        confidence=confidence,
        processed_at=db_complaint.processed_at.isoformat() + "Z",
        latitude=lat,
        longitude=lon,
        ip_address="Complaint Report"
    )
    
    if urgency in ["High", "Critical"]:
        # Auto-register suspect
        await register_suspect_if_new(payload.user_id, lat, lon, db)
        await manager.broadcast_alert(response_data.model_dump(by_alias=True))
        
    return response_data

# ----------------------------------------------------
# 3. Inspect Message
# ----------------------------------------------------
@app.post("/message", response_model=UnifiedResponse, dependencies=[Depends(get_api_key)])
async def inspect_message(
    payload: MessageCreate,
    db: AsyncSession = Depends(get_db)
):
    start_time = time.time()
    
    # Inspect communication text and URLs
    risk_score, risk_level, reasons, confidence = phishing_engine.score_message(
        content=payload.content,
        url=payload.url
    )
    
    # Save message in DB
    db_message = Message(
        user_id=payload.user_id,
        content=payload.content,
        url=payload.url,
        risk_score=risk_score,
        risk_level=risk_level,
        reasons=json.dumps(reasons),
        confidence=confidence
    )
    db.add(db_message)
    await db.commit()
    await db.refresh(db_message)
    
    latency_ms = (time.time() - start_time) * 1000
    
    log_event(
        event_type="message",
        user_id=payload.user_id,
        risk_score=risk_score,
        risk_level=risk_level,
        latency_ms=latency_ms
    )
    
    from app.correlation_engine import IP_PATTERN
    ip_match = IP_PATTERN.search(payload.content)
    if ip_match:
        ip_str = ip_match.group(0)
        lat, lon = ip_to_coords(ip_str)
    else:
        import hashlib
        h = int(hashlib.md5(payload.user_id.encode()).hexdigest(), 16)
        lat = 37.75 + (h % 500) / 10000.0
        lon = -122.45 + ((h // 500) % 500) / 10000.0
        ip_str = payload.url or "Direct Channel"
    response_data = UnifiedResponse(
        event_id=db_message.id,
        risk_score=risk_score,
        risk_level=risk_level,
        reasons=reasons,
        confidence=confidence,
        processed_at=db_message.processed_at.isoformat() + "Z",
        latitude=lat,
        longitude=lon,
        ip_address=ip_str
    )
    
    if risk_level in ["High", "Critical"]:
        # Auto-register suspect
        await register_suspect_if_new(payload.user_id, lat, lon, db)
        await manager.broadcast_alert(response_data.model_dump(by_alias=True))
        
    return response_data

# ----------------------------------------------------
# 4. WebSocket Broadcast Alert Channel (Supported paths /ws/alerts & /alerts)
# ----------------------------------------------------
@app.websocket("/ws/alerts")
@app.websocket("/alerts")
async def websocket_alerts(websocket: WebSocket, api_key: Optional[str] = None):
    resolved_api_key = api_key
    if not resolved_api_key:
        resolved_api_key = websocket.query_params.get("api_key")
    if not resolved_api_key:
        resolved_api_key = websocket.headers.get("x-api-key")
        
    if resolved_api_key != API_KEY:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
        
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)

# ----------------------------------------------------
# 5. CIST - Suspect Management
# ----------------------------------------------------
@app.post("/suspect", response_model=Suspect, dependencies=[Depends(get_api_key)])
async def create_suspect(payload: SuspectCreate, db: AsyncSession = Depends(get_db)):
    db_suspect = Suspect(
        name=payload.name,
        alias=payload.alias,
        status=payload.status or "Under Surveillance"
    )
    db.add(db_suspect)
    await db.commit()
    await db.refresh(db_suspect)
    
    log_event(
        event_type="suspect_created",
        user_id=db_suspect.id,
        risk_score=0.0,
        risk_level="Low",
        latency_ms=0.0
    )
    return db_suspect

@app.get("/suspects", dependencies=[Depends(get_api_key)])
async def get_all_suspects(db: AsyncSession = Depends(get_db)):
    stmt = select(Suspect)
    res = await db.execute(stmt)
    return res.scalars().all()

@app.post("/suspect/location", response_model=LocationLog, dependencies=[Depends(get_api_key)])
async def log_suspect_location(payload: LocationLogCreate, db: AsyncSession = Depends(get_db)):
    db_log = LocationLog(
        suspect_id=payload.suspect_id,
        latitude=payload.latitude,
        longitude=payload.longitude,
        source=payload.source or "IP Geolocation"
    )
    db.add(db_log)
    await db.commit()
    await db.refresh(db_log)
    return db_log

@app.post("/suspect/network-edge", dependencies=[Depends(get_api_key)])
async def create_network_edge(payload: dict, db: AsyncSession = Depends(get_db)):
    db_edge = NetworkEdge(
        suspect_id_a=payload["suspect_id_a"],
        suspect_id_b=payload["suspect_id_b"],
        relation_type=payload["relation_type"],
        weight=payload.get("weight", 1.0)
    )
    db.add(db_edge)
    await db.commit()
    await db.refresh(db_edge)
    return db_edge

@app.post("/suspect/offense", dependencies=[Depends(get_api_key)])
async def create_offense_history(payload: dict, db: AsyncSession = Depends(get_db)):
    db_offense = OffenseHistory(
        suspect_id=payload["suspect_id"],
        offense_type=payload["offense_type"],
        severity=payload.get("severity", "Medium")
      # Use default date
    )
    db.add(db_offense)
    await db.commit()
    await db.refresh(db_offense)
    return db_offense

@app.get("/suspect/{id}/movement-timeline", dependencies=[Depends(get_api_key)])
async def get_movement_timeline(id: str, db: AsyncSession = Depends(get_db)):
    start_time = time.time()
    res = await compute_movement_anomaly(id, db)
    latency_ms = (time.time() - start_time) * 1000
    
    log_event(
        event_type="movement_timeline",
        user_id=id,
        risk_score=res["risk_score"],
        risk_level=res["risk_level"],
        latency_ms=latency_ms
    )
    return res

@app.get("/suspect/{id}/network", dependencies=[Depends(get_api_key)])
async def get_network(id: str, depth: int = 2, db: AsyncSession = Depends(get_db)):
    start_time = time.time()
    res = await get_suspect_network(id, db, depth)
    latency_ms = (time.time() - start_time) * 1000
    
    log_event(
        event_type="network_query",
        user_id=id,
        risk_score=0.0,
        risk_level="Low",
        latency_ms=latency_ms
    )
    return res

@app.get("/suspect/{id}/risk-score", dependencies=[Depends(get_api_key)])
async def get_suspect_risk_score(id: str, db: AsyncSession = Depends(get_db)):
    start_time = time.time()
    res = await recidivism_model.predict_reoffend_risk(id, db)
    latency_ms = (time.time() - start_time) * 1000
    
    log_event(
        event_type="recidivism_prediction",
        user_id=id,
        risk_score=res["reoffend_probability"],
        risk_level=res["risk_level"],
        latency_ms=latency_ms
    )
    return res

# ----------------------------------------------------
# 6. CIST - Evidence & CCTV Engines
# ----------------------------------------------------
@app.post("/evidence/correlate", dependencies=[Depends(get_api_key)])
async def run_evidence_correlation(payload: EvidenceSearch, db: AsyncSession = Depends(get_db)):
    start_time = time.time()
    res = await correlate_evidence(payload.entity_value, db)
    latency_ms = (time.time() - start_time) * 1000
    
    log_event(
        event_type="evidence_correlate",
        user_id="N/A",
        risk_score=0.0,
        risk_level="Low",
        latency_ms=latency_ms
    )
    return res

@app.post("/cctv/scan", response_model=UnifiedResponse, dependencies=[Depends(get_api_key)])
async def scan_cctv_image(file: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    start_time = time.time()
    img_bytes = await file.read()
    res = await cctv_engine.scan_image(img_bytes, db)
    
    # CCTV Alert format
    import uuid
    event_id = str(uuid.uuid4())
    
    risk_score = res["confidence"]
    reasons = res["reasons"]
    
    if res["match_found"]:
        risk_level = res["matched_suspect"]["risk_level"]
        suspect_id = res["matched_suspect"]["id"]
    else:
        risk_level = "Low"
        suspect_id = "N/A"
        
    # Geolocate CCTV alert from suspect location log
    lat, lon = 37.7749, -122.4194
    if res["match_found"]:
        from app.models_investigation import LocationLog
        loc_stmt = select(LocationLog).where(LocationLog.suspect_id == suspect_id).order_by(LocationLog.timestamp.desc())
        loc_res = await db.execute(loc_stmt)
        latest_loc = loc_res.scalars().first()
        if latest_loc:
            lat, lon = latest_loc.latitude, latest_loc.longitude

    response_data = UnifiedResponse(
        event_id=event_id,
        risk_score=risk_score,
        risk_level=risk_level,
        reasons=reasons,
        confidence=res["confidence"] if res["match_found"] else 0.95,
        processed_at=datetime.utcnow().isoformat() + "Z",
        source="CCTV",
        latitude=lat,
        longitude=lon,
        ip_address="Surveillance Feed #12"
    )
    
    latency_ms = (time.time() - start_time) * 1000
    log_event(
        event_type="cctv_scan",
        user_id=suspect_id,
        risk_score=risk_score,
        risk_level=risk_level,
        latency_ms=latency_ms
    )
    
    # Broadcast alert if High or Critical
    if risk_level in ["High", "Critical"]:
        await manager.broadcast_alert(response_data.model_dump(by_alias=True))
        
    return response_data

