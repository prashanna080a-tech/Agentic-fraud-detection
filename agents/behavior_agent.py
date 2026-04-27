import json
import os
import numpy as np
from sklearn.ensemble import IsolationForest
 
# Load user profiles once when the file is imported
PROFILES_PATH = os.path.join(os.path.dirname(__file__), '..', 'user_profiles.json')
 
with open(PROFILES_PATH) as f:
    USER_PROFILES = json.load(f)
 
 
# ── Train a simple Isolation Forest per user ──────────────────────────────────
# Isolation Forest is an unsupervised anomaly detection model.
# We train it on "normal" transactions for each user.
# When a new transaction comes in, it scores how anomalous it is.
 
def build_isolation_forest(profile):
    """
    Build training data from user's normal behavior profile.
    Each row = [amount, hour] representing a normal transaction.
    We generate synthetic normal transactions based on their profile.
    """
    avg     = profile["avg_amount"]
    max_amt = profile["max_usual_amount"]
    hours   = profile["usual_hours"]
 
    # Generate 200 synthetic normal transactions for this user
    normal_transactions = []
    for _ in range(200):
        amount = np.random.uniform(avg * 0.5, max_amt)
        hour   = np.random.choice(hours)
        normal_transactions.append([amount, hour])
 
    X = np.array(normal_transactions)
 
    # Train Isolation Forest
    # contamination=0.05 means we expect 5% of transactions to be anomalies
    model = IsolationForest(n_estimators=100, contamination=0.05, random_state=42)
    model.fit(X)
    return model
 
 
# Pre-train a model for each user in profiles
ISOLATION_MODELS = {}
for uid, profile in USER_PROFILES.items():
    ISOLATION_MODELS[uid] = build_isolation_forest(profile)
 
 
def behavior_agent(transaction):
    user_id  = transaction["user_id"]
    amount   = transaction["amount"]
    hour     = transaction["hour"]
    merchant = transaction["merchant"]
 
    # ── 1. Cold start: no profile for this user ───────────────────────────────
    # Challenge 3 from the spec: new users with no behavioral history
    # Solution: use population averages instead of just flagging them
    if user_id not in USER_PROFILES:
        population_avg    = 2000
        population_max    = 10000
        population_hours  = list(range(7, 22))
 
        amount_suspicious = amount > population_max * 2
        hour_suspicious   = hour not in population_hours
 
        score = 0.5
        if amount_suspicious:
            score += 0.2
        if hour_suspicious:
            score += 0.2
 
        return {
            "agent":  "behavior",
            "score":  round(score, 2),
            "reason": f"New user — compared to population averages. Amount suspicious: {amount_suspicious} | Hour suspicious: {hour_suspicious}",
        }
 
    profile = USER_PROFILES[user_id]
 
    # ── 2. Isolation Forest anomaly score ─────────────────────────────────────
    model       = ISOLATION_MODELS[user_id]
    raw_score   = model.decision_function([[amount, hour]])[0]
    if_score    = max(0, min(1, 0.5 - raw_score))
 
    # ── 3. Rule-based checks ──────────────────────────────────────────────────
    avg_amount      = profile["avg_amount"]
    max_usual       = profile["max_usual_amount"]
    usual_hours     = profile["usual_hours"]
    known_merchants = profile["known_merchants"]
    amount_ratio    = amount / avg_amount
 
    if amount > max_usual * 3:
        amount_score  = 0.95
        amount_reason = f"NRs {amount} is {round(amount_ratio)}x their average (NRs {avg_amount})"
    elif amount > max_usual:
        amount_score  = 0.7
        amount_reason = f"NRs {amount} exceeds their usual max of NRs {max_usual}"
    elif amount > avg_amount * 2:
        amount_score  = 0.4
        amount_reason = f"NRs {amount} is {round(amount_ratio)}x their average"
    else:
        amount_score  = 0.1
        amount_reason = f"NRs {amount} is within normal range"
 
    if hour not in usual_hours:
        hour_score  = 0.75
        hour_reason = f"Hour {hour} is outside their usual hours {usual_hours[0]}-{usual_hours[-1]}"
    else:
        hour_score  = 0.1
        hour_reason = f"Hour {hour} is within their normal activity window"
 
    if merchant not in known_merchants:
        merchant_score  = 0.7
        merchant_reason = f"'{merchant}' is not in their known merchants list"
    else:
        merchant_score  = 0.1
        merchant_reason = f"'{merchant}' is a known merchant for this user"
 
    # ── 4. Final score ────────────────────────────────────────────────────────
    final_score = (
        if_score       * 0.30 +
        amount_score   * 0.40 +
        hour_score     * 0.15 +
        merchant_score * 0.15
    )
 
    return {
        "agent":           "behavior",
        "score":           round(final_score, 2),
        "reason":          f"{amount_reason} | {hour_reason} | {merchant_reason}",
        "isolation_score": round(if_score, 2),
        "amount_score":    amount_score,
        "hour_score":      hour_score,
        "merchant_score":  merchant_score,
    }
 
 
# ── Quick test ─────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    sys.path.append("E:\\fraud-detection")
    from transaction_generator import sita_fraud_scenario, sita_normal_scenario, borderline_scenario
 
    print("=== SITA FRAUD TRANSACTION ===")
    result = behavior_agent(sita_fraud_scenario())
    for key, value in result.items():
        print(f"  {key}: {value}")
 
    print("\n=== SITA NORMAL TRANSACTION ===")
    result = behavior_agent(sita_normal_scenario())
    for key, value in result.items():
        print(f"  {key}: {value}")
 
    print("\n=== BORDERLINE TRANSACTION ===")
    result = behavior_agent(borderline_scenario())
    for key, value in result.items():
        print(f"  {key}: {value}")
 
    print("\n=== NEW USER (cold start) ===")
    new_user_txn = {
        "user_id": "unknown_999",
        "amount": 25000,
        "hour": 3,
        "merchant": "some_merchant",
        "device_location": (27.7172, 85.3240),
        "account_location": (27.7172, 85.3240),
    }
    result = behavior_agent(new_user_txn)
    for key, value in result.items():
        print(f"  {key}: {value}")
 