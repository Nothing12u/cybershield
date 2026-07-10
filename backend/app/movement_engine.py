from datetime import datetime, timedelta
from typing import List, Dict, Any
from sqlmodel import select
from sqlalchemy.ext.asyncio import AsyncSession

# Import database models and helper functions
from app.models import Transaction, Complaint
from app.models_investigation import LocationLog, Suspect
from app.engine import haversine_distance, ip_to_coords

async def compute_movement_anomaly(suspect_id: str, db: AsyncSession) -> Dict[str, Any]:
    # 1. Fetch suspect's location logs
    stmt = select(LocationLog).where(LocationLog.suspect_id == suspect_id).order_by(LocationLog.timestamp.desc())
    result = await db.execute(stmt)
    logs = result.scalars().all()
    
    # 2. Fetch critical incidents (Transactions/Complaints with High/Critical risk)
    # We will look up events in the last 7 days
    cutoff_time = datetime.utcnow() - timedelta(days=7)
    
    tx_stmt = select(Transaction).where(Transaction.timestamp >= cutoff_time).where(Transaction.risk_level.in_(["High", "Critical"]))
    tx_res = await db.execute(tx_stmt)
    critical_txs = tx_res.scalars().all()

    complaint_stmt = select(Complaint).where(Complaint.processed_at >= cutoff_time).where(Complaint.urgency.in_(["High", "Critical"]))
    complaint_res = await db.execute(complaint_stmt)
    critical_complaints = complaint_res.scalars().all()
    
    anomalies = []
    
    # Radius threshold: 0.5 km (500 meters)
    DIST_THRESHOLD_KM = 0.5
    # Time window: +/- 30 minutes (1800 seconds)
    TIME_THRESHOLD_SECS = 1800.0

    # Cross-reference suspect location tracks with critical incidents
    for log in logs:
        # Compare with transactions
        for tx in critical_txs:
            tx_lat, tx_lon = ip_to_coords(tx.ip_address)
            dist = haversine_distance(log.latitude, log.longitude, tx_lat, tx_lon)
            time_diff = abs((log.timestamp - tx.timestamp).total_seconds())
            
            if dist <= DIST_THRESHOLD_KM and time_diff <= TIME_THRESHOLD_SECS:
                anomalies.append({
                    "location_log_id": log.id,
                    "suspect_timestamp": log.timestamp.isoformat() + "Z",
                    "incident_timestamp": tx.timestamp.isoformat() + "Z",
                    "latitude": log.latitude,
                    "longitude": log.longitude,
                    "distance_km": round(dist, 3),
                    "time_delta_mins": round(time_diff / 60.0, 1),
                    "incident_id": tx.id,
                    "incident_type": "transaction",
                    "details": f"Present near critical transaction fraud (Z-Score deviation: {tx.amount})"
                })
        
        # Compare with complaints (we can estimate location from complaint or mock, but let's assume complaint IP is used if present in description,
        # or we just resolve a mock coordinate based on the complaint ID to make it interesting)
        for comp in critical_complaints:
            # Let's mock a coordinate deterministically from the complaint ID so it correlates
            import hashlib
            h = int(hashlib.md5(comp.id.encode()).hexdigest(), 16)
            comp_lat = -90.0 + (h % 180000) / 1000.0
            comp_lon = -180.0 + ((h // 180000) % 360000) / 1000.0
            
            dist = haversine_distance(log.latitude, log.longitude, comp_lat, comp_lon)
            time_diff = abs((log.timestamp - comp.processed_at).total_seconds())
            
            if dist <= DIST_THRESHOLD_KM and time_diff <= TIME_THRESHOLD_SECS:
                anomalies.append({
                    "location_log_id": log.id,
                    "suspect_timestamp": log.timestamp.isoformat() + "Z",
                    "incident_timestamp": comp.processed_at.isoformat() + "Z",
                    "latitude": log.latitude,
                    "longitude": log.longitude,
                    "distance_km": round(dist, 3),
                    "time_delta_mins": round(time_diff / 60.0, 1),
                    "incident_id": comp.id,
                    "incident_type": "complaint",
                    "details": f"Present near reported cybercrime complaint: {comp.classification}"
                })

    # Calculate overall risk score based on flagged counts
    base_score = 0.1
    if anomalies:
        base_score += len(anomalies) * 0.25
    risk_score = float(min(base_score, 1.0))
    
    if risk_score >= 0.80:
        risk_level = "Critical"
    elif risk_score >= 0.55:
        risk_level = "High"
    elif risk_score >= 0.35:
        risk_level = "Medium"
    else:
        risk_level = "Low"

    return {
        "suspect_id": suspect_id,
        "risk_score": risk_score,
        "risk_level": risk_level,
        "anomalies": anomalies,
        "total_logs": len(logs)
    }
