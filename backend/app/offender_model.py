from datetime import datetime
from typing import Dict, List, Any, Tuple
import numpy as np
from sklearn.linear_model import LogisticRegression
from sqlmodel import select
from sqlalchemy.ext.asyncio import AsyncSession

# Import database models
from app.models_investigation import OffenseHistory, Suspect

class RecidivismModel:
    def __init__(self):
        self.clf = LogisticRegression(random_state=42)
        self._train_model()

    def _train_model(self):
        """Train a baseline logistic regression classifier on synthetic recidivism logs."""
        np.random.seed(42)
        # Features: [priors_count, recency_days, avg_severity, trend_slope]
        
        # 1. Low risk (low priors, high recency (inactive), low severity, negative trend)
        low_risk = np.random.normal(loc=[1.0, 200.0, 1.2, -0.4], scale=[0.5, 50.0, 0.3, 0.1], size=(50, 4))
        # Ensure logical bounds
        low_risk[:, 0] = np.clip(low_risk[:, 0], 0, None)
        low_risk[:, 1] = np.clip(low_risk[:, 1], 10, None)
        low_risk[:, 2] = np.clip(low_risk[:, 2], 1.0, 4.0)
        low_labels = np.zeros(50)
        
        # 2. High risk (high priors, low recency (recent), high severity, positive trend)
        high_risk = np.random.normal(loc=[5.0, 15.0, 3.2, 0.5], scale=[1.5, 8.0, 0.5, 0.2], size=(50, 4))
        high_risk[:, 0] = np.clip(high_risk[:, 0], 1, None)
        high_risk[:, 1] = np.clip(high_risk[:, 1], 1, None)
        high_risk[:, 2] = np.clip(high_risk[:, 2], 1.0, 4.0)
        high_labels = np.ones(50)
        
        X = np.vstack([low_risk, high_risk])
        y = np.concatenate([low_labels, high_labels])
        
        self.clf.fit(X, y)

    async def predict_reoffend_risk(self, suspect_id: str, db: AsyncSession) -> Dict[str, Any]:
        """Calculates features dynamically from suspect offense history and runs prediction."""
        # 1. Fetch Offense History
        stmt = select(OffenseHistory).where(OffenseHistory.suspect_id == suspect_id).order_by(OffenseHistory.date.asc())
        res = await db.execute(stmt)
        history = res.scalars().all()
        
        reasons = []
        
        if not history:
            # Low baseline risk for clean suspects
            return {
                "suspect_id": suspect_id,
                "reoffend_probability": 0.05,
                "risk_level": "Low",
                "features": {
                    "priors_count": 0,
                    "recency_days": 365,
                    "avg_severity": 0.0,
                    "trend_slope": 0.0
                },
                "reasons": ["No prior criminal offense history recorded."]
            }
            
        # 2. Feature calculations
        priors_count = len(history)
        
        # Recency (days since latest offense)
        latest_date = history[-1].date
        recency_days = (datetime.utcnow() - latest_date).days
        recency_days = max(recency_days, 0)
        
        # Average Severity (Low=1, Medium=2, High=3, Critical=4)
        severity_map = {"Low": 1.0, "Medium": 2.0, "High": 3.0, "Critical": 4.0}
        severities = [severity_map.get(o.severity, 2.0) for o in history]
        avg_severity = float(np.mean(severities))
        
        # Trend slope (difference between latest and earliest, simple proxy)
        if len(severities) > 1:
            trend_slope = float(severities[-1] - severities[0])
        else:
            trend_slope = 0.0
            
        # Run inference
        features = np.array([[float(priors_count), float(recency_days), float(avg_severity), float(trend_slope)]])
        prob = float(self.clf.predict_proba(features)[0][1])  # prob of class 1 (recidivist)
        
        # Compile explanations/reasons
        if priors_count > 3:
            reasons.append(f"Multiple priors detected ({priors_count} previous offense records)")
        if recency_days < 30:
            reasons.append(f"High recency of offense (latest recorded {recency_days} days ago)")
        if avg_severity >= 2.5:
            reasons.append(f"Aggravated historical severity profile (average rating: {avg_severity:.1f}/4.0)")
        if trend_slope > 0.0:
            reasons.append("Escalating offense severity trend flagged in history")
            
        if not reasons:
            reasons.append("Offense history presents low recidivism parameters.")
            
        # Determine risk level
        if prob >= 0.85:
            risk_level = "Critical"
        elif prob >= 0.60:
            risk_level = "High"
        elif prob >= 0.35:
            risk_level = "Medium"
        else:
            risk_level = "Low"
            
        # Update suspect table status with computed risk parameters in background
        suspect_stmt = select(Suspect).where(Suspect.id == suspect_id)
        sus_res = await db.execute(suspect_stmt)
        suspect = sus_res.scalar_one_or_none()
        if suspect:
            suspect.risk_score = prob
            suspect.risk_level = risk_level
            db.add(suspect)
            await db.commit()

        return {
            "suspect_id": suspect_id,
            "reoffend_probability": round(prob, 4),
            "risk_level": risk_level,
            "features": {
                "priors_count": priors_count,
                "recency_days": recency_days,
                "avg_severity": round(avg_severity, 2),
                "trend_slope": round(trend_slope, 2)
            },
            "reasons": reasons
        }

recidivism_model = RecidivismModel()
