import redis
 
# Connect to Redis
r = redis.Redis(host='localhost', port=6379, decode_responses=True)
 
def velocity_agent(transaction):
    user_id = transaction["user_id"]
    amount  = transaction["amount"]
    hour    = transaction["hour"]
 
    # ── 1. Transaction frequency check ────────────────────────────────────────
    # Every time a transaction comes in, we increment a counter for that user.
    # The counter automatically expires after 5 minutes (300 seconds).
    # So this always answers: "how many transactions in the last 5 minutes?"
 
    freq_key   = f"freq:{user_id}"
    freq_count = r.incr(freq_key)        # increment by 1, returns new value
    r.expire(freq_key, 300)              # reset counter after 5 minutes
 
    # ── 2. Daily spend check ──────────────────────────────────────────────────
    # Track total amount spent today per user.
    # Expires after 24 hours (86400 seconds).
 
    spend_key   = f"spend:{user_id}"
    daily_spend = r.incrbyfloat(spend_key, amount)
    r.expire(spend_key, 86400)
 
    # ── 3. Score calculation ──────────────────────────────────────────────────
    # frequency score: more than 5 transactions in 5 min = very suspicious
    if freq_count >= 5:
        freq_score = 0.9
    elif freq_count >= 3:
        freq_score = 0.6
    else:
        freq_score = 0.1
 
    # daily spend score: more than NRs 50,000 in a day = suspicious
    if daily_spend >= 50000:
        spend_score = 0.8
    elif daily_spend >= 20000:
        spend_score = 0.5
    else:
        spend_score = 0.1
 
    # off-hours score: transactions between midnight and 5 AM = suspicious
    if 0 <= hour <= 5:
        hour_score = 0.7
    else:
        hour_score = 0.1
 
    # final score = weighted average of all three signals
    final_score = (freq_score * 0.4) + (spend_score * 0.3) + (hour_score * 0.3)
 
    return {
        "agent":       "velocity",
        "score":       round(final_score, 2),
        "reason":      f"{freq_count} txns in 5min | NRs {daily_spend} today | hour={hour}",
        "freq_count":  freq_count,
        "daily_spend": daily_spend,
        "hour":        hour,
    }
 
 
# ── Quick test ─────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    sys.path.append("E:\\fraud-detection")
    from transaction_generator import sita_fraud_scenario, sita_normal_scenario
 
    print("=== SITA FRAUD TRANSACTION ===")
    result = velocity_agent(sita_fraud_scenario())
    for key, value in result.items():
        print(f"  {key}: {value}")
 
    print("\n=== SITA NORMAL TRANSACTION ===")
    result = velocity_agent(sita_normal_scenario())
    for key, value in result.items():
        print(f"  {key}: {value}")