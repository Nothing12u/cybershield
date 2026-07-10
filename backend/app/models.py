from datetime import datetime
from typing import Optional
import uuid
from sqlmodel import SQLModel, Field

class Transaction(SQLModel, table=True):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    user_id: str
    amount: float
    ip_address: str
    device_fingerprint: Optional[str] = Field(default=None)
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    risk_score: float
    risk_level: str
    reasons: str  # JSON-serialized list of strings
    confidence: float
    processed_at: datetime = Field(default_factory=datetime.utcnow)

class Complaint(SQLModel, table=True):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    user_id: str
    description: str
    classification: str
    urgency: str
    risk_score: float
    risk_level: str
    reasons: str  # JSON-serialized list of strings
    confidence: float
    processed_at: datetime = Field(default_factory=datetime.utcnow)

class Message(SQLModel, table=True):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    user_id: str
    content: str
    url: Optional[str] = None
    risk_score: float
    risk_level: str
    reasons: str  # JSON-serialized list of strings
    confidence: float
    processed_at: datetime = Field(default_factory=datetime.utcnow)
