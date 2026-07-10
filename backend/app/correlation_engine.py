import re
from typing import Dict, List, Any
from sqlmodel import select
from sqlalchemy.ext.asyncio import AsyncSession

# Import database models
from app.models import Transaction, Complaint, Message

# Regex compiled patterns
PHONE_PATTERN = re.compile(r'\b(?:\+?\d{1,3}[- ]?)?\(?[2-9]\d{2}\)?[- ]?\d{3}[- ]?\d{4}\b')
ACCOUNT_PATTERN = re.compile(r'\b\d{8,16}\b')
IP_PATTERN = re.compile(r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b')
NAME_PATTERN = re.compile(r'\b[A-Z][a-z]+ [A-Z][a-z]+\b')

def extract_entities(text: str) -> Dict[str, List[str]]:
    """Regex-based high-fidelity entity extraction from raw text."""
    phones = PHONE_PATTERN.findall(text)
    accounts = ACCOUNT_PATTERN.findall(text)
    ips = IP_PATTERN.findall(text)
    names = NAME_PATTERN.findall(text)
    
    # Filter valid IPs (make sure Octets are <= 255)
    valid_ips = []
    for ip in ips:
        parts = ip.split('.')
        if all(0 <= int(p) <= 255 for p in parts):
            valid_ips.append(ip)
            
    # De-duplicate lists
    return {
        "phone": list(set(phones)),
        "account": list(set(accounts)),
        "ip": list(set(valid_ips)),
        "name": list(set(names))
    }

async def correlate_evidence(entity_value: str, db: AsyncSession) -> List[Dict[str, Any]]:
    """Cross-references entity value across transactions, complaints, and messages tables."""
    correlated_records = []
    val_like = f"%{entity_value}%"
    
    # 1. Search Transactions (matches user_id, ip_address, or exact amount as string)
    tx_stmt = select(Transaction).where(
        (Transaction.user_id == entity_value) | 
        (Transaction.ip_address == entity_value)
    )
    tx_res = await db.execute(tx_stmt)
    transactions = tx_res.scalars().all()
    for tx in transactions:
        correlated_records.append({
            "id": tx.id,
            "table": "transaction",
            "user_id": tx.user_id,
            "summary": f"Transaction amount: ${tx.amount} | IP: {tx.ip_address}",
            "risk_level": tx.risk_level,
            "risk_score": tx.risk_score,
            "date": tx.timestamp.isoformat() + "Z"
        })
        
    # 2. Search Complaints (matches user_id, description content)
    comp_stmt = select(Complaint).where(
        (Complaint.user_id == entity_value) | 
        (Complaint.description.like(val_like))
    )
    comp_res = await db.execute(comp_stmt)
    complaints = comp_res.scalars().all()
    for comp in complaints:
        correlated_records.append({
            "id": comp.id,
            "table": "complaint",
            "user_id": comp.user_id,
            "summary": f"Incident ({comp.classification}): {comp.description[:80]}...",
            "risk_level": comp.urgency,
            "risk_score": comp.risk_score,
            "date": comp.processed_at.isoformat() + "Z"
        })
        
    # 3. Search Messages (matches user_id, content, url)
    msg_stmt = select(Message).where(
        (Message.user_id == entity_value) | 
        (Message.content.like(val_like)) | 
        (Message.url.like(val_like))
    )
    msg_res = await db.execute(msg_stmt)
    messages = msg_res.scalars().all()
    for msg in messages:
        correlated_records.append({
            "id": msg.id,
            "table": "message",
            "user_id": msg.user_id,
            "summary": f"Message: {msg.content[:80]}..." + (f" (URL: {msg.url})" if msg.url else ""),
            "risk_level": msg.risk_level,
            "risk_score": msg.risk_score,
            "date": msg.processed_at.isoformat() + "Z"
        })
        
    # Sort by date descending
    correlated_records.sort(key=lambda x: x["date"], reverse=True)
    return correlated_records
