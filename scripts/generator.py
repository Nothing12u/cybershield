import asyncio
import random
import sys
import time
from typing import List
from faker import Faker
import httpx
import numpy as np

# Configuration
API_URL = "http://localhost:8000"
API_KEY = "CYBERSHIELD_SECRET_KEY"
HEADERS = {
    "X-API-Key": API_KEY,
    "Content-Type": "application/json"
}

fake = Faker()

# Skewed Pareto/Log-normal transaction amounts
def generate_skewed_amount() -> float:
    amount = np.random.lognormal(mean=3.2, sigma=1.3)
    return max(round(float(amount), 2), 1.0)

WHITELIST = ["google.com", "paypal.com", "chase.com", "bankofamerica.com"]
TYPOSQUATS = ["paypa1.com", "g00gle.com", "chase-login-secure.com", "bankofamerlca.com"]

PHISHING_PHRASES = [
    "Verify your account immediately to prevent suspension.",
    "Urgent action required! Confirm your identity.",
    "Your OTP code is 9841. Do not share it.",
    "Login to secure your transactions at once.",
    "Suspicious activity detected on your profile, reset password."
]

COMPLAINT_SAMPLES = [
    ("Someone hacked my social media and is messaging my contacts.", "identity_theft"),
    ("My laptop files are locked and encrypted! They demand a payment of 1 bitcoin.", "ransomware"),
    ("I saw unauthorized bank transfers on my checking account.", "financial_fraud"),
    ("Got an email pretending to be my bank, they stole my logging details.", "phishing"),
    ("People are cyberbullying me on my Instagram posts, sending hateful messages.", "cyberbullying"),
    ("A hacker got into our company SQL database and deleted user tables.", "hacking")
]

# CCTV Mock Images: we will upload a tiny mock PNG block
MOCK_IMAGE_BYTES = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\n\x00\x00\x00\n\x08\x02\x00\x00\x00\x02\xeb\xb3Q\x00\x00\x00\x02IDATx\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\x1a\x19\x19\x19\x00\x00\x00\x00IEND\xaeB`\x82'

async def send_transaction(client: httpx.AsyncClient, user_id: str, amount: float, ip: str):
    payload = {"user_id": user_id, "amount": amount, "ip_address": ip}
    try:
        start_time = time.time()
        resp = await client.post(f"{API_URL}/transaction", json=payload)
        latency = (time.time() - start_time) * 1000
        print(f"[TX] User: {user_id} | Amount: ${amount} | IP: {ip} | Status: {resp.status_code} | Latency: {latency:.1f}ms", flush=True)
        return resp.json()
    except Exception as e:
        print(f"[TX ERROR] {e}", file=sys.stderr, flush=True)
        return None

async def send_complaint(client: httpx.AsyncClient, user_id: str, description: str):
    payload = {"user_id": user_id, "description": description}
    try:
        start_time = time.time()
        resp = await client.post(f"{API_URL}/complaint", json=payload)
        latency = (time.time() - start_time) * 1000
        print(f"[COMPLAINT] User: {user_id} | Status: {resp.status_code} | Latency: {latency:.1f}ms", flush=True)
        return resp.json()
    except Exception as e:
        print(f"[COMPLAINT ERROR] {e}", file=sys.stderr, flush=True)
        return None

async def send_message(client: httpx.AsyncClient, user_id: str, content: str, url: str = None):
    payload = {"user_id": user_id, "content": content}
    if url:
        payload["url"] = url
    try:
        start_time = time.time()
        resp = await client.post(f"{API_URL}/message", json=payload)
        latency = (time.time() - start_time) * 1000
        print(f"[MESSAGE] User: {user_id} | Status: {resp.status_code} | Latency: {latency:.1f}ms", flush=True)
        return resp.json()
    except Exception as e:
        print(f"[MESSAGE ERROR] {e}", file=sys.stderr, flush=True)
        return None

async def send_location(client: httpx.AsyncClient, suspect_id: str, lat: float, lon: float, source: str = "Cell Tower"):
    payload = {"suspect_id": suspect_id, "latitude": lat, "longitude": lon, "source": source}
    try:
        resp = await client.post(f"{API_URL}/suspect/location", json=payload)
        print(f"[CIST GPS] Suspect: {suspect_id} | Coord: ({lat:.4f}, {lon:.4f}) | Source: {source}", flush=True)
    except Exception as e:
        print(f"[CIST GPS ERROR] {e}", file=sys.stderr, flush=True)

async def trigger_cctv_scan(client: httpx.AsyncClient):
    try:
        # Submit mock image to CCTV engine
        files = {'file': ('POI_match.png', MOCK_IMAGE_BYTES, 'image/png')}
        start_time = time.time()
        resp = await client.post(f"{API_URL}/cctv/scan", files=files)
        latency = (time.time() - start_time) * 1000
        print(f"[CCTV MATCH] Match alerts broadcasted. Status: {resp.status_code} | Latency: {latency:.1f}ms", flush=True)
    except Exception as e:
        print(f"[CCTV ERROR] {e}", file=sys.stderr, flush=True)

async def trigger_high_velocity_attack(client: httpx.AsyncClient):
    target_user = f"attack_vector_{random.randint(1000, 9999)}@adversary.io"
    ip = "198.51.100.42"
    amount = 499.99
    print(f"\n>>> LAUNCHING HIGH-VELOCITY ATTACK VECTOR: {target_user} <<<\n", flush=True)
    for i in range(5):
        await send_transaction(client, target_user, amount, ip)
        await asyncio.sleep(0.4)
        
    # Simultaneously fire a suspect track point at this location (unusual presence anomaly!)
    # IP 198.51.100.42 resolves to specific lat/lon in hash mapping
    from app.engine import ip_to_coords
    lat, lon = ip_to_coords(ip)
    await send_location(client, "suspect_01", lat, lon, "CCTV Match")

async def trigger_typosquatting_phishing_attack(client: httpx.AsyncClient):
    target_user = f"phishing_target_{random.randint(1000, 9999)}@victim.net"
    url = random.choice(TYPOSQUATS)
    phrase = random.choice(PHISHING_PHRASES)
    print(f"\n>>> LAUNCHING TYPOSQUATTING & PHISHING ATTACK: URL={url} <<<\n", flush=True)
    await send_message(client, target_user, phrase, url)

async def trigger_critical_ransomware_complaint(client: httpx.AsyncClient):
    target_user = f"ransom_victim_{random.randint(1000, 9999)}@corphack.com"
    description = "CRITICAL ALERT: Ransomware locked all our files and encrypted our database server! They demand 5 bitcoin at once."
    print(f"\n>>> LAUNCHING CRITICAL RANSOMWARE INCIDENT REPORT <<<\n", flush=True)
    await send_complaint(client, target_user, description)

async def main():
    print("====================================================")
    print("CyberShield + CIST Adversarial Data Generator Initialized")
    print(f"Targeting Backend URL: {API_URL}")
    print("====================================================")
    
    async with httpx.AsyncClient(headers={"X-API-Key": API_KEY}, timeout=15.0) as client:
        iteration = 0
        suspects_list = ["suspect_01", "suspect_02", "suspect_03"]
        base_lat, base_lon = 37.7749, -122.4194  // San Francisco center
        
        while True:
            iteration += 1
            action_roll = random.random()
            
            # Periodically stream CIST suspect tracks (location logs)
            current_suspect = random.choice(suspects_list)
            # Add small random walk walk drift
            lat = base_lat + random.uniform(-0.02, 0.02)
            lon = base_lon + random.uniform(-0.02, 0.02)
            await send_location(client, current_suspect, lat, lon)
            
            # Every 15th iteration runs a scheduled attack pattern
            if iteration % 15 == 0:
                attack_type = random.choice(["velocity", "phishing", "ransomware", "cctv"])
                if attack_type == "velocity":
                    await trigger_high_velocity_attack(client)
                elif attack_type == "phishing":
                    await trigger_typosquatting_phishing_attack(client)
                elif attack_type == "ransomware":
                    await trigger_critical_ransomware_complaint(client)
                elif attack_type == "cctv":
                    await trigger_cctv_scan(client)
            else:
                # Normal streams
                user_id = fake.email()
                if action_roll < 0.65:
                    amount = generate_skewed_amount()
                    ip = fake.ipv4()
                    await send_transaction(client, user_id, amount, ip)
                elif action_roll < 0.85:
                    phrase = "System configurations look correct. Access is normal."
                    url = random.choice(WHITELIST) if random.random() < 0.4 else None
                    await send_message(client, user_id, phrase, url)
                else:
                    desc, _ = random.choice(COMPLAINT_SAMPLES)
                    if random.random() < 0.3:
                        desc = "Requesting information on how to reset corporate VPN passwords."
                    await send_complaint(client, user_id, desc)
            
            delay = random.uniform(1.5, 3.0)
            await asyncio.sleep(delay)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nGenerator stopped by user.")
