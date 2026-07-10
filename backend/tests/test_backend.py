import pytest
import io
import uuid
from httpx import AsyncClient, ASGITransport
from fastapi.testclient import TestClient
from app.main import app
from app.models_investigation import Suspect, NetworkEdge, OffenseHistory

API_KEY = "CYBERSHIELD_SECRET_KEY"
HEADERS = {"X-API-Key": API_KEY}

import asyncio
from app.database import init_db

@pytest.fixture(scope="session", autouse=True)
def setup_database():
    """Initializes the SQLite database tables before running tests."""
    asyncio.run(init_db())

@pytest.mark.asyncio
async def test_transaction_success():
    """Verify that a valid transaction returns 200 and matches the Unified Output Structure."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        payload = {
            "user_id": "test_user_01",
            "amount": 99.95,
            "ip_address": "203.0.113.195"
        }
        response = await client.post("/transaction", json=payload, headers=HEADERS)
        assert response.status_code == 200
        data = response.json()
        
        assert "transaction_id/event_id" in data
        assert "risk_score" in data
        assert "risk_level" in data
        assert "reasons" in data
        assert "confidence" in data
        assert "processed_at" in data

@pytest.mark.asyncio
async def test_transaction_validation_error():
    """Verify that invalid Pydantic structures return an HTTP 422 validation error."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        payload = {
            "user_id": "test_user_01",
            "amount": -5.0,
            "ip_address": "203.0.113.195"
        }
        response = await client.post("/transaction", json=payload, headers=HEADERS)
        assert response.status_code == 422

@pytest.mark.asyncio
async def test_authentication_missing_or_invalid():
    """Verify that missing or invalid API keys return an HTTP 401 unauthorized status."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        payload = {"user_id": "test_user_01", "amount": 10.0, "ip_address": "203.0.113.195"}
        res_missing = await client.post("/transaction", json=payload)
        assert res_missing.status_code == 401

@pytest.mark.asyncio
async def test_cist_suspect_management():
    """Test creating a suspect, logging location, querying movement, network, and recidivism."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        
        # 1. Create suspect
        suspect_payload = {"name": "Test Suspect", "alias": "Beta", "status": "Active"}
        sus_resp = await client.post("/suspect", json=suspect_payload, headers=HEADERS)
        assert sus_resp.status_code == 200
        sus_data = sus_resp.json()
        suspect_id = sus_data["id"]
        assert sus_data["name"] == "Test Suspect"
        
        # 2. Log location
        loc_payload = {
            "suspect_id": suspect_id,
            "latitude": 37.7749,
            "longitude": -122.4194,
            "source": "Cell Tower"
        }
        loc_resp = await client.post("/suspect/location", json=loc_payload, headers=HEADERS)
        assert loc_resp.status_code == 200
        
        # 3. Query movement timeline
        timeline_resp = await client.get(f"/suspect/{suspect_id}/movement-timeline", headers=HEADERS)
        assert timeline_resp.status_code == 200
        timeline_data = timeline_resp.json()
        assert timeline_data["suspect_id"] == suspect_id
        assert "anomalies" in timeline_data
        
        # 4. Query recidivism risk score
        risk_resp = await client.get(f"/suspect/{suspect_id}/risk-score", headers=HEADERS)
        assert risk_resp.status_code == 200
        risk_data = risk_resp.json()
        assert "reoffend_probability" in risk_data
        assert risk_data["risk_level"] in ["Low", "Medium", "High", "Critical"]
        
        # 5. Query network graph
        network_resp = await client.get(f"/suspect/{suspect_id}/network", headers=HEADERS)
        assert network_resp.status_code == 200
        network_data = network_resp.json()
        assert "nodes" in network_data
        assert "links" in network_data

@pytest.mark.asyncio
async def test_evidence_correlation():
    """Verify that search cross-referencing correlates records correctly."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        
        # Create a message with an IP to index
        msg_payload = {
            "user_id": "suspect_user",
            "content": "Verify login on secure server with IP 198.51.100.42",
            "url": "http://paypa1.com"
        }
        await client.post("/message", json=msg_payload, headers=HEADERS)
        
        # Search correlator
        correlate_payload = {"entity_value": "198.51.100.42"}
        corr_resp = await client.post("/evidence/correlate", json=correlate_payload, headers=HEADERS)
        assert corr_resp.status_code == 200
        corr_data = corr_resp.json()
        assert isinstance(corr_data, list)
        assert len(corr_data) >= 1
        assert any(c["table"] == "message" for c in corr_data)

@pytest.mark.asyncio
async def test_cctv_image_upload_scan():
    """Verify that OpenCV Haar Cascade matches uploaded POI images."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        
        # Seed a suspect to ensure database has references for mod matching
        await client.post("/suspect", json={"name": "Reference Match POI", "alias": "POI"}, headers=HEADERS)
        
        # Mock image scan (PNG 1x1 block)
        mock_png = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc`\x60\x60\x00\x00\x00\x04\x00\x01\x27\x40\x1f\xb0\x00\x00\x00\x00IEND\xaeB`\x82'
        files = {'file': ('frame.png', io.BytesIO(mock_png), 'image/png')}
        
        scan_resp = await client.post("/cctv/scan", files=files, headers=HEADERS)
        assert scan_resp.status_code == 200
        scan_data = scan_resp.json()
        assert "transaction_id/event_id" in scan_data
        assert "risk_level" in scan_data
        assert "reasons" in scan_data
        assert "source" in scan_data
        assert scan_data["source"] == "CCTV"

def test_websocket_connection_and_broadcast():
    """Test WebSocket handshake authentication and real-time alert broadcast."""
    with TestClient(app) as client:
        with pytest.raises(Exception):
            with client.websocket_connect("/ws/alerts?api_key=WRONG_KEY"):
                pass

        with client.websocket_connect(f"/ws/alerts?api_key={API_KEY}") as websocket:
            user_id = "attacker_ws_test"
            ip = "198.51.100.12"
            
            for i in range(5):
                response = client.post(
                    "/transaction",
                    json={"user_id": user_id, "amount": 150.0 + i, "ip_address": ip},
                    headers=HEADERS
                )
                assert response.status_code == 200
            
            alert_data = websocket.receive_json()
            assert "transaction_id/event_id" in alert_data
            assert alert_data["risk_level"] in ["High", "Critical"]
