from pydantic import BaseModel, Field, field_validator
from typing import List, Optional
from datetime import datetime

# Input schemas with validation
class TransactionCreate(BaseModel):
    user_id: str = Field(..., min_length=1, description="Unique identifier for the user")
    amount: float = Field(..., gt=0, description="Transaction amount (must be positive)")
    ip_address: str = Field(..., min_length=7, description="IPv4 or IPv6 address")
    device_fingerprint: Optional[str] = Field(None, description="Optional browser hardware configuration fingerprint hash")

class ComplaintCreate(BaseModel):
    user_id: str = Field(..., min_length=1, description="Unique identifier for the user")
    description: str = Field(..., min_length=5, description="Cybercrime incident description")

class MessageCreate(BaseModel):
    user_id: str = Field(..., min_length=1, description="Unique identifier for the user")
    content: str = Field(..., min_length=1, description="Message communication text")
    url: Optional[str] = Field(None, description="Optional URL embedded in the message")

# CIST Input schemas
class SuspectCreate(BaseModel):
    name: str = Field(..., min_length=1)
    alias: Optional[str] = None
    status: Optional[str] = "Under Surveillance"

class LocationLogCreate(BaseModel):
    suspect_id: str = Field(...)
    latitude: float = Field(...)
    longitude: float = Field(...)
    source: Optional[str] = "IP Geolocation"

class EvidenceSearch(BaseModel):
    entity_value: str = Field(..., min_length=1)

# Unified output contract
class UnifiedResponse(BaseModel):
    event_id: str = Field(..., serialization_alias="transaction_id/event_id")
    risk_score: float = Field(..., ge=0.0, le=1.0)
    risk_level: str  # "Low", "Medium", "High", "Critical"
    reasons: List[str]
    confidence: float = Field(..., ge=0.0, le=1.0)
    processed_at: str  # ISO-8601 String
    source: str = Field("FRAUD", description="Alert origin: FRAUD, CCTV, or NETWORK")
    latitude: Optional[float] = Field(None, description="Optional geolocated latitude of the alert")
    longitude: Optional[float] = Field(None, description="Optional geolocated longitude of the alert")
    ip_address: Optional[str] = Field(None, description="Optional IP address triggering the alert")
    device_fingerprint: Optional[str] = Field(None, description="Optional browser device fingerprint hash")
    is_proxy: Optional[bool] = Field(None, description="Indicates if VPN, Proxy, or Tor was detected on the IP")
    evidences: List[dict] = Field(default_factory=list, description="Cross-module evidence items supporting the threat classification")

    model_config = {
        "populate_by_name": True,
        "json_schema_extra": {
            "example": {
                "transaction_id/event_id": "4a73db67-cd34-4b53-b31c-6d2745347dbf",
                "risk_score": 0.85,
                "risk_level": "Critical",
                "reasons": ["Velocity Limit Exceeded (4/min)", "High Geo-Velocity detected"],
                "confidence": 0.91,
                "processed_at": "2026-07-10T10:34:56.123456Z"
            }
        }
    }
