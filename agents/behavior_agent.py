import json
import os
import numpy as np
from sklearn.ensemble import IsolationForest

PROFILES_PATH = os.path.join(os.path.dirname(__file__), '..', 'user_profiles.json')

with open(PROFILES_PATH) as f:
    USER_PROFILES = json.load(f)


def build_isolation_forest(profile):
    avg     = profile["avg_amount"]
    max_amt = profile["max_usual_amount"]
    hours   = profile["usual_hours"]

    normal_transactions = []
    for _ in range(200):
        amount = np.random.uniform(avg * 0.5, max_amt)
        hour   = np.random.choice(hours)
        normal_transactions.append([amount, hour])

    X     = np.array(normal_transactions)
    model = IsolationForest(n_estimators=100, contamination=0.05, random_state=42)
    model.fit(X)
    return model


ISOLATION_MODELS = {}
for uid, profile in USER_PROFILES.items():
    ISOLATION_MODELS[uid] = build_isolation_forest(profile)


def behavior_agent(transaction):
    user_id   = transaction["user_id"]
    amount    = transaction["amount"]
    hour      = transaction["hour"]
    merchant  = transaction["merchant"]
    device_id = transaction.get("device_id", "unknown")

    # ── 1. Cold start ─────────────────────────────────────────────────────────
    if user_id not in USER_PROFILES:
        population_avg   = 2000
        population_max   = 10000
        population_hours = list(range(7, 22))

        score = 0.5
        if amount > population_max * 2: score += 0.2
        if hour not in population_hours: score += 0.2

        return {
            "agent":  "behavior",
            "score":  round(score, 2),
            "reason": f"New user — population avg used. Amount suspicious: {amount > population_max * 2} | Hour suspicious: {hour not in population_hours}",
        }

    profile = USER_PROFILES[user_id]

    # ── 2. Isolation Forest score ─────────────────────────────────────────────
    model     = ISOLATION_MODELS[user_id]
    raw_score = model.decision_function([[amount, hour]])[0]
    if_score  = max(0, min(1, 0.5 - raw_score))

    # ── 3. Amount check ───────────────────────────────────────────────────────
    avg_amount   = profile["avg_amount"]
    max_usual    = profile["max_usual_amount"]
    amount_ratio = amount / avg_amount

    if amount > max_usual * 3:
        amount_score  = 0.95
        amount_reason = f"NRs {amount} is {round(amount_ratio)}x their average (NRs {avg_amount})"
    elif amount > max_usual:
        amount_score  = 0.7
        amount_reason = f"NRs {amount} exceeds usual max of NRs {max_usual}"
    elif amount > avg_amount * 2:
        amount_score  = 0.4
        amount_reason = f"NRs {amount} is {round(amount_ratio)}x their average"
    else:
        amount_score  = 0.1
        amount_reason = f"NRs {amount} is within normal range"

    # ── 4. Hour check ─────────────────────────────────────────────────────────
    usual_hours = profile["usual_hours"]
    if hour not in usual_hours:
        hour_score  = 0.75
        hour_reason = f"Hour {hour} outside usual hours {usual_hours[0]}-{usual_hours[-1]}"
    else:
        hour_score  = 0.1
        hour_reason = f"Hour {hour} within normal window"

    # ── 5. Merchant check ─────────────────────────────────────────────────────
    known_merchants = profile["known_merchants"]
    if merchant not in known_merchants:
        merchant_score  = 0.7
        merchant_reason = f"'{merchant}' not in known merchants"
    else:
        merchant_score  = 0.1
        merchant_reason = f"'{merchant}' is a known merchant"

    # ── 6. Device check ───────────────────────────────────────────────────────
    known_devices = profile.get("known_devices", [])
    if device_id not in known_devices and device_id != "unknown":
        device_score  = 0.6
        device_reason = f"Unknown device '{device_id}'"
    else:
        device_score  = 0.1
        device_reason = f"Known device '{device_id}'"

    # ── 7. Final score ────────────────────────────────────────────────────────
    final_score = (
        if_score       * 0.20 +
        amount_score   * 0.35 +
        hour_score     * 0.15 +
        merchant_score * 0.15 +
        device_score   * 0.15
    )

    return {
        "agent":           "behavior",
        "score":           round(final_score, 2),
        "reason":          f"{amount_reason} | {hour_reason} | {merchant_reason} | {device_reason}",
        "isolation_score": round(if_score, 2),
        "amount_score":    amount_score,
        "hour_score":      hour_score,
        "merchant_score":  merchant_score,
        "device_score":    device_score,
    }


if __name__ == "__main__":
    import sys
    sys.path.append("E:\\fraud-detection")
    from transaction_generator import (
        sita_fraud_scenario,
        sita_normal_scenario,
        borderline_scenario,
        you_pokhara_to_gorkha,
    )

    scenarios = [
        ("SITA FRAUD",         sita_fraud_scenario()),
        ("SITA NORMAL",        sita_normal_scenario()),
        ("BORDERLINE",         borderline_scenario()),
        ("POKHARA → GORKHA",   you_pokhara_to_gorkha()),
    ]

    for name, txn in scenarios:
        print(f"\n=== {name} ===")
        result = behavior_agent(txn)
        for k, v in result.items(): print(f"  {k}: {v}")