import redis

r = redis.Redis(host='localhost', port=6379, decode_responses=True)


def velocity_agent(transaction):
    user_id   = transaction["user_id"]
    amount    = transaction["amount"]
    hour      = transaction["hour"]
    device_id = transaction.get("device_id", "unknown")
    location  = transaction.get("device_location", (0, 0))
    timestamp = transaction.get("timestamp", "")

    # ── 1. Frequency check ────────────────────────────────────────────────────
    freq_key   = f"freq:{user_id}"
    freq_count = r.incr(freq_key)
    r.expire(freq_key, 300)   # reset after 5 minutes

    # ── 2. Daily spend check ──────────────────────────────────────────────────
    spend_key   = f"spend:{user_id}"
    daily_spend = r.incrbyfloat(spend_key, amount)
    r.expire(spend_key, 86400)  # reset after 24 hours

    # ── 3. Store last location, timestamp, device for geo agent ──────────────
    # Geo agent will read these on the NEXT transaction to calculate speed
    r.set(f"last_location:{user_id}",  f"{location[0]},{location[1]}")
    r.set(f"last_timestamp:{user_id}", timestamp)
    r.set(f"last_device:{user_id}",    device_id)

    # ── 4. Score calculation ──────────────────────────────────────────────────
    if freq_count >= 5:
        freq_score = 0.9
    elif freq_count >= 3:
        freq_score = 0.6
    else:
        freq_score = 0.1

    if daily_spend >= 50000:
        spend_score = 0.8
    elif daily_spend >= 20000:
        spend_score = 0.5
    else:
        spend_score = 0.1

    if 0 <= hour <= 5:
        hour_score = 0.7
    else:
        hour_score = 0.1

    final_score = (freq_score * 0.4) + (spend_score * 0.3) + (hour_score * 0.3)

    return {
        "agent":       "velocity",
        "score":       round(final_score, 2),
        "reason":      f"{freq_count} txns in 5min | NRs {daily_spend} today | hour={hour}",
        "freq_count":  freq_count,
        "daily_spend": daily_spend,
        "hour":        hour,
    }


if __name__ == "__main__":
    import sys
    sys.path.append("E:\\fraud-detection")
    from transaction_generator import sita_fraud_scenario, sita_normal_scenario

    print("=== SITA FRAUD ===")
    r_result = velocity_agent(sita_fraud_scenario())
    for k, v in r_result.items(): print(f"  {k}: {v}")

    print("\n=== SITA NORMAL ===")
    r_result = velocity_agent(sita_normal_scenario())
    for k, v in r_result.items(): print(f"  {k}: {v}")