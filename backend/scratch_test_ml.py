import sys
import os
import numpy as np
from datetime import datetime, timedelta

# Add backend directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.engine import fraud_engine, cache, ip_to_telemetry

def generate_test_data():
    """
    Generates a test dataset of transactions with ground truth labels.
    - Label 0: Legitimate Transaction
    - Label 1: Fraudulent Transaction (Anomaly)
    """
    np.random.seed(101)
    dataset = []

    # 1. Generate Legitimate Samples (Normal distributions)
    # [Amount, Velocity (last 7 days), Geo-Velocity (km/h)]
    for i in range(100):
        amount = float(np.random.normal(50.0, 15.0))
        amount = max(5.0, amount)
        velocity = int(np.random.randint(1, 4))
        geo_velocity = float(np.random.uniform(0.0, 50.0))  # Standard car/train speeds
        
        dataset.append({
            "user_id": f"legit_user_{i}",
            "amount": amount,
            "ip_address": f"198.51.100.{i+1}",
            "device_fingerprint": "DF-999B22",
            "features": [velocity, amount, geo_velocity],
            "ground_truth": 0
        })

    # 2. Generate Fraudulent Samples (Extreme spikes / Anomaly distributions)
    # [Amount, Velocity (last 7 days), Geo-Velocity (km/h)]
    for i in range(25):
        # Scenario A: Massive amount spike
        amount = float(np.random.normal(5000.0, 1000.0))
        velocity = int(np.random.randint(1, 3))
        geo_velocity = float(np.random.uniform(0.0, 10.0))
        
        dataset.append({
            "user_id": f"fraud_user_amount_{i}",
            "amount": amount,
            "ip_address": f"203.0.113.{i+1}",
            "device_fingerprint": "DF-F4401A",
            "features": [velocity, amount, geo_velocity],
            "ground_truth": 1
        })

    for i in range(25):
        # Scenario B: High speed velocity (Impossible Travel)
        amount = float(np.random.normal(45.0, 10.0))
        amount = max(5.0, amount)
        velocity = int(np.random.randint(8, 12))  # Exceeds limit
        geo_velocity = float(np.random.uniform(1200.0, 2500.0))  # Impossible travel
        
        dataset.append({
            "user_id": f"fraud_user_travel_{i}",
            "amount": amount,
            "ip_address": f"198.51.100.{i+100}",
            "device_fingerprint": "DF-7788C9",
            "features": [velocity, amount, geo_velocity],
            "ground_truth": 1
        })

    return dataset

def run_ml_evaluation():
    print("=" * 60)
    print("      CYBERSHIELD ML FRAUD CLASSIFICATION PERFORMANCE TEST")
    print("=" * 60)
    print("Model Under Test: Isolation Forest (unsupervised outlier detection)")
    print("Testing Size    : 150 Transactions (100 Legitimate, 50 Anomalous)")
    print("-" * 60)
    
    test_dataset = generate_test_data()
    
    true_positives = 0
    false_positives = 0
    true_negatives = 0
    false_negatives = 0
    
    for sample in test_dataset:
        user_id = sample["user_id"]
        amount = sample["amount"]
        ip = sample["ip_address"]
        ground_truth = sample["ground_truth"]
        
        # Seed cache mock state to match the generated features
        velocity, amt, geo_vel = sample["features"]
        
        # Clean cache history for test isolation
        cache.history[user_id] = []
        
        # Populate history to simulate velocity
        now = datetime.utcnow()
        is_fraud_amount = "amount" in user_id
        is_fraud_travel = "travel" in user_id
        
        # Populate history
        for v in range(velocity):
            # If checking amount spike, historical transactions have normal amounts
            hist_amount = 50.0 if is_fraud_amount else amount
            # If checking velocity/geo-velocity, spacing is in seconds, and IP changes
            hist_ip = "8.8.8.8" if (is_fraud_travel and v == 0) else ip
            hist_time = now - timedelta(seconds=(v+1)*5) if is_fraud_travel else now - timedelta(days=v+1)
            
            cache.add_transaction(
                user_id=user_id,
                timestamp=hist_time,
                amount=hist_amount,
                ip_address=hist_ip
            )
            
        # Add current transaction
        cache.add_transaction(
            user_id=user_id,
            timestamp=now,
            amount=amount,
            ip_address=ip
        )
        
        # Execute model classification
        score, risk_level, reasons, confidence = fraud_engine.score_transaction(
            user_id=user_id,
            amount=amount,
            ip_address=ip
        )
        
        # Decide prediction (if risk score >= 0.50 (Medium/High/Critical) -> Fraud prediction)
        prediction = 1 if score >= 0.50 else 0
        
        if prediction == 1 and ground_truth == 1:
            true_positives += 1
        elif prediction == 1 and ground_truth == 0:
            false_positives += 1
        elif prediction == 0 and ground_truth == 0:
            true_negatives += 1
        elif prediction == 0 and ground_truth == 1:
            false_negatives += 1

    # Calculate metrics
    total = len(test_dataset)
    accuracy = (true_positives + true_negatives) / total
    precision = true_positives / (true_positives + false_positives) if (true_positives + false_positives) > 0 else 0
    recall = true_positives / (true_positives + false_negatives) if (true_positives + false_negatives) > 0 else 0
    f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
    
    # Render results
    print("\n[+] CLASSIFICATION METRICS REPORT:")
    print(f"    - Accuracy    : {accuracy:.4f} ({accuracy*100:.2f}%)")
    print(f"    - Precision   : {precision:.4f} ({precision*100:.2f}%)")
    print(f"    - Recall (DR) : {recall:.4f} ({recall*100:.2f}%)")
    print(f"    - F1-Score    : {f1:.4f} ({f1*100:.2f}%)")
    print("-" * 60)
    
    print("\n[+] CONFUSION MATRIX:")
    print("                   Predicted LEGIT    Predicted FRAUD")
    print(f"Actual LEGIT       {true_negatives:<18} {false_positives:<18} (TN / FP)")
    print(f"Actual FRAUD       {false_negatives:<18} {true_positives:<18} (FN / TP)")
    print("-" * 60)

    print("\n[+] ASCII PERFORMANCE VISUALIZATION:")
    # Print bar chart of prediction accuracy
    legit_acc = true_negatives / 100
    fraud_acc = true_positives / 50
    
    print(f"Legit Accuracy:  [{'#' * int(legit_acc * 20)}{'-' * (20 - int(legit_acc * 20))}] {legit_acc*100:.1f}%")
    print(f"Fraud Detection: [{'#' * int(fraud_acc * 20)}{'-' * (20 - int(fraud_acc * 20))}] {fraud_acc*100:.1f}%")
    print("=" * 60)

if __name__ == "__main__":
    run_ml_evaluation()
