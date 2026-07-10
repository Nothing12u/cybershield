# CyberShield // Real-Time Fraud & Cybercrime Detection Platform

CyberShield is a real-time, high-throughput digital fraud and cybercrime detection platform designed for CAPSTONE/Hackathon demonstrations. It simulates a production-grade enterprise Security Operations Center (SOC) containing:
1. **Asynchronous FastAPI Backend**: Feature engineering (transaction velocity, amount deviation, geo-velocity), ML inference (Scikit-Learn IsolationForest for transaction analysis, TF-IDF + LogisticRegression for complaint classification), and threat heuristic rules.
2. **React Dashboard**: Connected via WebSockets, built with Vite and styled with a dark, glowing Tailwind CSS theme.
3. **Synthetic Generator**: Asynchronous multi-threaded data generator simulating adversarial events.
4. **Automated Testing Suite**: Integration tests (`pytest`) and end-to-end tests (`Playwright`).

---

## Installation & Setup

### 1. Prerequisites
- Python 3.9+
- Node.js 16+

### 2. Backend Setup
```bash
cd backend
python -m venv venv
# Windows
.\venv\Scripts\activate
# macOS/Linux
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Frontend Setup
```bash
cd ../frontend
npm install
```

---

## Running the Platform

To view the live dashboard and streams, launch the services in separate terminals:

### Terminal 1: Start Backend API
```bash
cd backend
# Windows (activate venv first)
.\venv\Scripts\activate
uvicorn app.main:app --reload --port 8000
```
*API logs structured JSON natively to stdout, ready for Splunk/ELK parsing.*

### Terminal 2: Start React SOC Dashboard
```bash
cd frontend
npm run dev
```
*Open [http://localhost:3000](http://localhost:3000) in your browser.*

### Terminal 3: Start Adversarial Synthetic Generator
```bash
cd scripts
# Windows (activate backend venv first to access dependencies)
..\backend\venv\Scripts\activate
python generator.py
```
*Fires random and malicious payloads. Watch the dashboard timeline populate automatically over WebSockets.*

---

## Verification & Automated Testing

### 1. Run Backend Pytest Suite
```bash
cd backend
# Activate venv
pytest -v tests/test_backend.py
```
*Verifies endpoints, schema constraints, invalid headers, and simulates WebSocket broadcasts.*

### 2. Run E2E Playwright Tests
```bash
cd frontend
# Install Playwright browsers (if first time)
npx playwright install chromium
# Run tests
npx playwright test
```
*Launches headless chromium, submits a phishing attack, and asserts the DOM renders red badges and expanded lists correctly.*

---

## Manual Validation Checklist

Use the **Adversarial Testing Consoles** on the React dashboard to manually submit these exact inputs to test specific engine rules:

### 1. Phishing & Scam URL Detection (Message Tab)
- **To trigger Typosquatting Warning:**
  - Input `url` = `http://paypa1.com` or `http://chase-login-secure.com`
  - *Result:* **High** or **Critical** alert. The accordion will display *"Possible Typosquatting detected (domain resembles...)"*.
- **To trigger High URL Entropy Warning:**
  - Input `url` = `http://zxlkwqjdsapqom.info`
  - *Result:* **Medium** or **High** alert. The accordion will display *"High URL Entropy detected"*.
- **To trigger credential-harvesting NLP rules:**
  - Input `content` = *"Verify your account immediately or we will lock it. Input your OTP code."*
  - *Result:* **High/Critical** alert. The accordion will display *"Matched 2 predictive phishing text pattern(s)"*.

### 2. Stateful Feature Analytics (Transaction Tab)
- **To trigger Transaction Velocity:**
  - Fill the User ID = `attacker_velocity` and IP = `192.168.1.1`.
  - Click the **Run Analysis** button 5 times within 10 seconds.
  - *Result:* The 5th submission will trigger a **Critical** alert. The reasons will show: *"Velocity Limit Exceeded (5 transactions/min)"*.
- **To trigger Amount Deviation (Z-Score):**
  - First, submit a few transactions of **$10.00** for a single User ID (e.g. `user_deviation`) to establish a baseline.
  - Next, submit a transaction of **$950.00** for the same User ID.
  - *Result:* **High** or **Critical** alert. The accordion reasons will show: *"High Amount Deviation (Z-score: 5.xx)"*.

### 3. Incident Complaint Classification (Complaint Tab)
- **To trigger Ransomware Urgency (Overriding Category & Critical Urgency):**
  - Input `description` = *"All company databases and system logs have been encrypted by hackers. They want us to pay bitcoin to decrypt."*
  - *Result:* **Critical** alert. The accordion reasons will show: *"Immediate override trigger: ransomware indicator keywords found ['encrypt', 'bitcoin', 'decrypt']"*.
- **To trigger Hacking Classification:**
  - Input `description` = *"An intruder broke into our external web server and stole user data."*
  - *Result:* **High** alert. Classified category is `hacking`.
