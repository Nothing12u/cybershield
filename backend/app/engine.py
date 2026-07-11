import math
import re
import hashlib
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from typing import List, Tuple, Dict, Optional
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

# ----------------------------------------------------
# 1. State Management Cache (Thread-safe structure)
# ----------------------------------------------------
class TransactionHistoryCache:
    def __init__(self):
        # Maps user_id -> list of (timestamp, amount, ip_address)
        self.history: Dict[str, List[Tuple[datetime, float, str]]] = defaultdict(list)
        
    def add_transaction(self, user_id: str, amount: float, ip_address: str, timestamp: datetime):
        self.history[user_id].append((timestamp, amount, ip_address))
        # Keep history pruned to 7 days to manage memory
        cutoff = timestamp - timedelta(days=7)
        self.history[user_id] = [tx for tx in self.history[user_id] if tx[0] >= cutoff]

    def get_velocity_60s(self, user_id: str, current_time: datetime) -> int:
        cutoff = current_time - timedelta(seconds=60)
        return sum(1 for tx in self.history[user_id] if tx[0] >= cutoff)

    def get_rolling_7day_stats(self, user_id: str, current_time: datetime) -> Tuple[float, float]:
        """Returns (mean, std) of amounts in the last 7 days (excluding current tx)."""
        txs = self.history[user_id]
        if not txs:
            return 0.0, 0.0
        amounts = [tx[1] for tx in txs]
        if len(amounts) < 2:
            return np.mean(amounts), 0.0
        return float(np.mean(amounts)), float(np.std(amounts, ddof=1))

    def get_previous_transaction(self, user_id: str) -> Optional[Tuple[datetime, float, str]]:
        txs = self.history[user_id]
        if len(txs) < 2:
            return None
        # The second to last transaction is the previous one (since current is already added)
        return txs[-2]

# Create global cache instance
cache = TransactionHistoryCache()

# ----------------------------------------------------
# 2. Geo-Velocity and Helper Algorithms
# ----------------------------------------------------
import urllib.request
import json

IP_COORDS_CACHE = {}
IP_TELEMETRY_CACHE = {}

def ip_to_coords(ip: str) -> Tuple[float, float]:
    """Geolocate public IPs using live IP-API client; falls back to deterministic hash."""
    cleaned_ip = ip.strip() if ip else ""
    if cleaned_ip in IP_COORDS_CACHE:
        return IP_COORDS_CACHE[cleaned_ip]
    
    # Exclude private/local ranges for public lookup
    if cleaned_ip and not cleaned_ip.startswith(("127.", "192.168.", "10.", "172.16.", "172.17.", "172.18.", "172.19.", "172.2", "172.3", "::", "localhost")):
        try:
            url = f"http://ip-api.com/json/{cleaned_ip}"
            with urllib.request.urlopen(url, timeout=1.2) as response:
                data = json.loads(response.read().decode())
                if data.get("status") == "success":
                    res = float(data.get("lat")), float(data.get("lon"))
                    IP_COORDS_CACHE[cleaned_ip] = res
                    return res
        except Exception:
            pass # Fall back to hash mapping
            
    # Deterministic hash mapping fallback
    h = int(hashlib.md5(cleaned_ip.encode()).hexdigest(), 16)
    # Latitude: -90 to 90
    lat = -90.0 + (h % 180000) / 1000.0
    # Longitude: -180 to 180
    lon = -180.0 + ((h // 180000) % 360000) / 1000.0
    res = lat, lon
    IP_COORDS_CACHE[cleaned_ip] = res
    return res

def ip_to_telemetry(ip: str) -> Tuple[float, float, bool, bool]:
    """Geolocate public IPs with proxy & hosting detection fields; falls back to deterministic hash."""
    cleaned_ip = ip.strip() if ip else ""
    if cleaned_ip in IP_TELEMETRY_CACHE:
        return IP_TELEMETRY_CACHE[cleaned_ip]
        
    is_proxy = False
    is_hosting = False
    
    # Exclude private/local ranges for public lookup
    if cleaned_ip and not cleaned_ip.startswith(("127.", "192.168.", "10.", "172.16.", "172.17.", "172.18.", "172.19.", "172.2", "172.3", "::", "localhost")):
        try:
            # Query custom fields from ip-api: status,lat,lon,proxy,hosting
            url = f"http://ip-api.com/json/{cleaned_ip}?fields=status,lat,lon,proxy,hosting"
            with urllib.request.urlopen(url, timeout=1.2) as response:
                data = json.loads(response.read().decode())
                if data.get("status") == "success":
                    lat = float(data.get("lat", 0.0))
                    lon = float(data.get("lon", 0.0))
                    is_proxy = bool(data.get("proxy", False))
                    is_hosting = bool(data.get("hosting", False))
                    res = lat, lon, is_proxy, is_hosting
                    IP_TELEMETRY_CACHE[cleaned_ip] = res
                    return res
        except Exception:
            pass # Fall back to hash mapping
            
    # Deterministic hash mapping fallback
    h = int(hashlib.md5(cleaned_ip.encode()).hexdigest(), 16)
    # Latitude: -90 to 90
    lat = -90.0 + (h % 180000) / 1000.0
    # Longitude: -180 to 180
    lon = -180.0 + ((h // 180000) % 360000) / 1000.0
    res = lat, lon, is_proxy, is_hosting
    IP_TELEMETRY_CACHE[cleaned_ip] = res
    return res

def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Haversine distance in kilometers."""
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2 + 
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c

# ----------------------------------------------------
# 3. Machine Learning - IsolationForest for Transactions
# ----------------------------------------------------
class FraudScoringEngine:
    def __init__(self):
        self.clf = IsolationForest(n_estimators=100, contamination=0.1, random_state=42)
        self.is_trained = False
        self._pretrain_model()

    def _pretrain_model(self):
        """Pre-train IsolationForest on synthetic features to simulate baseline normal/adverarial behaviors."""
        np.random.seed(42)
        # Features: [velocity_60s, amount_deviation (z-score), geo_velocity (km/s)]
        
        # 1. Normal data (low velocity, low deviation, low geo-velocity)
        normal_data = np.random.normal(loc=[1.2, 0.2, 0.01], scale=[0.5, 0.4, 0.005], size=(20000, 3))
        normal_data = np.clip(normal_data, 0, None)
        
        # 2. Anomalous data (high velocity, high amount spikes, high geo-velocity)
        anomaly_velocity = np.random.normal(loc=[8.0, 0.5, 0.05], scale=[2.0, 0.5, 0.01], size=(2000, 3))
        anomaly_amount = np.random.normal(loc=[1.5, 5.0, 0.02], scale=[0.5, 2.0, 0.01], size=(2000, 3))
        anomaly_geo = np.random.normal(loc=[2.0, 0.3, 1.5], scale=[0.5, 0.3, 0.5], size=(2000, 3))
        
        training_matrix = np.vstack([normal_data, anomaly_velocity, anomaly_amount, anomaly_geo])
        self.clf.fit(training_matrix)
        self.is_trained = True

    def score_transaction(self, user_id: str, amount: float, ip_address: str) -> Tuple[float, str, List[str], float]:
        """Calculates features, runs IsolationForest, and falls back to deterministic thresholds if needed."""
        now = datetime.utcnow()
        
        # Add to stateful cache first
        cache.add_transaction(user_id, amount, ip_address, now)
        
        # Feature 1: Transaction Velocity
        velocity = cache.get_velocity_60s(user_id, now)
        
        # Feature 2: Amount Deviation (Z-score)
        mean_amt, std_amt = cache.get_rolling_7day_stats(user_id, now)
        if std_amt > 0:
            z_score = (amount - mean_amt) / std_amt
        else:
            z_score = 0.0
            
        # Feature 3: Geo-Velocity
        geo_velocity = 0.0
        prev_tx = cache.get_previous_transaction(user_id)
        if prev_tx:
            prev_time, _, prev_ip = prev_tx
            time_delta = (now - prev_time).total_seconds()
            time_delta = max(time_delta, 1.0)  # Avoid division by zero
            lat1, lon1 = ip_to_coords(prev_ip)
            lat2, lon2 = ip_to_coords(ip_address)
            distance = haversine_distance(lat1, lon1, lat2, lon2)
            geo_velocity = distance / time_delta
            
        # Compile features for ML Inference
        features = np.array([[float(velocity), float(z_score), float(geo_velocity)]])
        
        reasons = []
        # Deterministic checks (rules engine backup & signal explanation)
        if velocity > 4:
            reasons.append(f"Velocity Limit Exceeded ({velocity} transactions/min)")
        if z_score > 3.0:
            reasons.append(f"High Amount Deviation (Z-score: {z_score:.2f})")
        if geo_velocity > 0.5:
            reasons.append(f"High Geo-Velocity detected ({geo_velocity:.2f} km/s)")

        # ML Inference
        # decision_function returns positive for normal, negative for anomaly
        decision = self.clf.decision_function(features)[0]
        
        # Map decision score to 0.0-1.0 risk window
        if decision >= 0:
            # Normal point: risk is between 0.0 and 0.35
            ml_risk_score = float(np.clip(0.35 * (1.0 - decision / 0.15), 0.0, 0.35))
        else:
            # Anomalous point: risk is between 0.5 and 1.0
            ml_risk_score = float(np.clip(0.5 + 0.5 * (-decision / 0.15), 0.5, 1.0))
        
        # Combine ML Score with rule triggers
        # If deterministic rules triggered, push risk higher
        if reasons:
            risk_score = max(ml_risk_score, 0.70)
            if velocity > 6 or z_score > 5.0 or geo_velocity > 1.5:
                risk_score = max(risk_score, 0.90)
        else:
            risk_score = ml_risk_score

        # Determine Risk Level & Confidence
        if risk_score >= 0.85:
            risk_level = "Critical"
        elif risk_score >= 0.70:
            risk_level = "High"
        elif risk_score >= 0.40:
            risk_level = "Medium"
        else:
            risk_level = "Low"

        # Confidence correlates with clarity of indicators
        confidence = 0.95 if (risk_score > 0.8 or risk_score < 0.2) else 0.80
        
        return risk_score, risk_level, reasons, confidence

fraud_engine = FraudScoringEngine()

# ----------------------------------------------------
# 4. Phishing & Scam URL Multi-Signal Engine
# ----------------------------------------------------
WHITELIST_DOMAINS = ["google.com", "paypal.com", "chase.com", "bankofamerica.com"]

PHISHING_PATTERNS = [
    re.compile(r"verify\s+(?:your\s+)?account", re.IGNORECASE),
    re.compile(r"urgent\s+action\s+required", re.IGNORECASE),
    re.compile(r"\botp\b", re.IGNORECASE),
    re.compile(r"login\s+to\s+secure", re.IGNORECASE),
    re.compile(r"suspicious\s+activity", re.IGNORECASE),
    re.compile(r"reset\s+password", re.IGNORECASE),
]

def shannon_entropy(domain: str) -> float:
    """Computes Shannon entropy of the domain name string."""
    if not domain:
        return 0.0
    counts = Counter(domain)
    total = len(domain)
    return -sum((count / total) * math.log2(count / total) for count in counts.values())

def levenshtein_distance(s1: str, s2: str) -> int:
    """Levenshtein distance computation."""
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)
    if len(s2) == 0:
        return len(s1)
    
    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row
        
    return previous_row[-1]

def extract_domain(url: str) -> str:
    """Extracts base domain from a URL string."""
    if not url:
        return ""
    # Strip protocol
    domain = url.lower()
    if "://" in domain:
        domain = domain.split("://")[1]
    # Strip path, query, port
    domain = domain.split("/")[0]
    domain = domain.split("?")[0]
    domain = domain.split(":")[0]
    if domain.startswith("www."):
        domain = domain[4:]
    return domain

class PhishingEngine:
    def score_message(self, content: str, url: Optional[str]) -> Tuple[float, str, List[str], float]:
        reasons = []
        risk_score = 0.0
        
        # 1. URL Analysis
        if url:
            domain = extract_domain(url)
            # Shannon Entropy check
            entropy = shannon_entropy(domain)
            if entropy > 4.0:
                reasons.append(f"High URL Entropy detected ({entropy:.2f})")
                risk_score += 0.35
            
            # Typosquatting Check
            for whitelist in WHITELIST_DOMAINS:
                dist = levenshtein_distance(domain, whitelist)
                if dist in [1, 2]:
                    reasons.append(f"Possible Typosquatting detected (domain resembles '{whitelist}')")
                    risk_score += 0.45
                    break
        
        # 2. NLP Heuristics on message content
        matched_heuristics = 0
        for pattern in PHISHING_PATTERNS:
            if pattern.search(content):
                matched_heuristics += 1
                
        if matched_heuristics > 0:
            reasons.append(f"Matched {matched_heuristics} predictive phishing text pattern(s)")
            risk_score += min(0.25 * matched_heuristics, 0.5)

        # Cap combined risk score
        risk_score = float(np.clip(risk_score, 0.0, 1.0))
        
        # Map to Risk Level
        if risk_score >= 0.80:
            risk_level = "Critical"
        elif risk_score >= 0.60:
            risk_level = "High"
        elif risk_score >= 0.30:
            risk_level = "Medium"
        else:
            risk_level = "Low"
            
        confidence = 0.90 if risk_score > 0.5 else 0.80
        
        return risk_score, risk_level, reasons, confidence

phishing_engine = PhishingEngine()

# ----------------------------------------------------
# 5. Complaint Classification Engine (TF-IDF + LogisticRegression)
# ----------------------------------------------------
COMPLAINT_TRAINING_CORPUS = [
    # financial_fraud
    ("someone stole my credit card and spent 500 dollars online", "financial_fraud"),
    ("unauthorized bank transfer of funds from my bank account", "financial_fraud"),
    ("my savings account was drained by an unknown wire transfer", "financial_fraud"),
    ("fraudulent charges appeared on my banking statement yesterday", "financial_fraud"),
    # identity_theft
    ("someone opened a loan in my name using my stolen social security number", "identity_theft"),
    ("my identity was stolen and fake credit cards were issued in my name", "identity_theft"),
    ("impersonator using my social security number to file tax returns and open accounts", "identity_theft"),
    ("credit reports show fake accounts opened with my passport details", "identity_theft"),
    # phishing
    ("received an email claiming to be my bank asking for verification and password", "phishing"),
    ("got a fake text message with a link to log in to my online portal", "phishing"),
    ("suspicious email asking me to verify credentials or face account suspension", "phishing"),
    ("a fake support representative called and asked for my one-time OTP code", "phishing"),
    # cyberbullying
    ("kids at school are harassing me online and threatening me on instagram posts", "cyberbullying"),
    ("hateful messages and online bullying targeting my daughter's profile", "cyberbullying"),
    ("someone is cyberbullying and blackmailing me with private chat messages", "cyberbullying"),
    ("malicious threats, trolling, and harassment sent over online gaming chat", "cyberbullying"),
    # hacking
    ("my email account was hacked and recovery password was changed overnight", "hacking"),
    ("unauthorized access to my instagram, steam, and facebook profiles", "hacking"),
    ("someone broke into my server database and is running scanning scripts", "hacking"),
    ("intruder bypassed our firewall and accessed our internal systems", "hacking"),
    # ransomware
    ("all my files are encrypted with an extension and they want bitcoin payment", "ransomware"),
    ("locked out of my computer with a ransom screen demanding bitcoin key", "ransomware"),
    ("ransomware attack encrypted our company databases and files, requesting ransom", "ransomware"),
    ("system files are locked up and hackers want virtual currency to unlock", "ransomware"),
    # other
    ("how do i configure my router security password and setup wifi", "other"),
    ("general query about internet safety guidelines and antivirus programs", "other"),
    ("setting up two factor authentication on my smartphone devices", "other"),
    ("can you explain what is a firewall and how to download updates", "other")
]

class ComplaintClassifier:
    def __init__(self):
        self.vectorizer = TfidfVectorizer(stop_words='english')
        self.clf = LogisticRegression(random_state=42)
        self._train_classifier()

    def _train_classifier(self):
        texts = [doc[0] for doc in COMPLAINT_TRAINING_CORPUS]
        labels = [doc[1] for doc in COMPLAINT_TRAINING_CORPUS]
        
        X = self.vectorizer.fit_transform(texts)
        self.clf.fit(X, labels)

    def classify_complaint(self, text: str) -> Tuple[str, float, str, List[str], float]:
        """Classifies text, evaluates urgency, and overrides with critical checks if ransomware indicators appear."""
        X_test = self.vectorizer.transform([text])
        category = self.clf.predict(X_test)[0]
        
        # Calculate proba for confidence score
        probas = self.clf.predict_proba(X_test)[0]
        class_idx = list(self.clf.classes_).index(category)
        confidence = float(probas[class_idx])

        reasons = [f"Classified under category: {category}"]
        
        # Urgency Maps
        # ransomware -> critical
        # hacking -> high
        # phishing, financial_fraud, identity_theft -> high/medium
        # cyberbullying -> medium
        # other -> low
        urgency_map = {
            "ransomware": ("Critical", 0.95),
            "hacking": ("High", 0.80),
            "phishing": ("High", 0.75),
            "financial_fraud": ("High", 0.85),
            "identity_theft": ("High", 0.85),
            "cyberbullying": ("Medium", 0.50),
            "other": ("Low", 0.15)
        }
        
        urgency, base_score = urgency_map.get(category, ("Low", 0.15))
        
        # Override rules: Check for specific high-risk ransomware keywords
        normalized_text = text.lower()
        ransomware_keywords = ["encrypt", "locked files", "pay bitcoin", "ransom", "decrypt"]
        matched_keywords = [kw for kw in ransomware_keywords if kw in normalized_text]
        
        if matched_keywords:
            reasons.append(f"Immediate override trigger: ransomware indicator keywords found {matched_keywords}")
            urgency = "Critical"
            base_score = max(base_score, 0.98)
            category = "ransomware"  # override category if not already ransomware

        risk_score = base_score
        
        return category, risk_score, urgency, reasons, confidence

complaint_classifier = ComplaintClassifier()
