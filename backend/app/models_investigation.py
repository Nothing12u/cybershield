from datetime import datetime
from typing import Optional
import uuid
from sqlmodel import SQLModel, Field

class Suspect(SQLModel, table=True):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    name: str = Field(..., min_length=1)
    alias: Optional[str] = None
    status: str = Field(default="Under Surveillance")  # "Active", "Under Surveillance", "Apprehended"
    risk_score: float = Field(default=0.0)
    risk_level: str = Field(default="Low")  # "Low", "Medium", "High", "Critical"
    created_at: datetime = Field(default_factory=datetime.utcnow)

class LocationLog(SQLModel, table=True):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    suspect_id: str = Field(..., foreign_key="suspect.id")
    latitude: float
    longitude: float
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    source: str = Field(default="IP Geolocation")  # "Cell Tower", "IP Geolocation", "CCTV Match"

class NetworkEdge(SQLModel, table=True):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    suspect_id_a: str = Field(..., foreign_key="suspect.id")
    suspect_id_b: str = Field(..., foreign_key="suspect.id")
    relation_type: str = Field(...)  # "Shared Counterparty", "Co-mentioned in Complaint", "Phone Link"
    weight: float = Field(default=1.0)  # Relationship strength 1.0-5.0
    created_at: datetime = Field(default_factory=datetime.utcnow)

class EvidenceEntity(SQLModel, table=True):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    entity_type: str = Field(...)  # "phone", "account", "ip", "name"
    entity_value: str = Field(...)
    source_record_id: str = Field(...)  # References ID in Transaction, Complaint, or Message
    source_table: str = Field(...)  # "transaction", "complaint", "message"
    extracted_at: datetime = Field(default_factory=datetime.utcnow)

class OffenseHistory(SQLModel, table=True):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    suspect_id: str = Field(..., foreign_key="suspect.id")
    offense_type: str = Field(...)  # "financial_fraud", "hacking", "phishing", "ransomware"
    date: datetime = Field(default_factory=datetime.utcnow)
    severity: str = Field(default="Medium")  # "Low", "Medium", "High", "Critical"
