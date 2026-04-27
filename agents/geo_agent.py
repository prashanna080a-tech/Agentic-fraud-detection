from haversine import haversine, Unit
 
def geo_agent(transaction):
    device_location  = transaction["device_location"]   # (lat, lon) of login device
    account_location = transaction["account_location"]  # (lat, lon) of user's normal location
 
    # ── 1. Calculate real-world distance between two GPS points ───────────────
    # haversine() takes two (lat, lon) tuples and returns distance in km
    # This works for ANY two locations anywhere in the world
 
    distance_km = haversine(device_location, account_location, unit=Unit.KILOMETERS)
 
    # ── 2. Score based on distance ────────────────────────────────────────────
    # Logic: the farther the device is from the user's normal location,
    # the more suspicious the transaction is.
    #
    # 0–10 km   → same city, totally normal          → score 0.1
    # 10–50 km  → nearby city, slightly unusual      → score 0.3
    # 50–150 km → different region, suspicious       → score 0.6
    # 150+ km   → impossible or very high risk       → score 0.95
 
    if distance_km <= 10:
        score  = 0.1
        reason = f"Device is {round(distance_km, 1)}km away — same area, normal"
    elif distance_km <= 50:
        score  = 0.3
        reason = f"Device is {round(distance_km, 1)}km away — nearby, slightly unusual"
    elif distance_km <= 150:
        score  = 0.6
        reason = f"Device is {round(distance_km, 1)}km away — different region, suspicious"
    else:
        score  = 0.95
        reason = f"Device is {round(distance_km, 1)}km away — impossible travel, very high risk"
 
    return {
        "agent":       "geo",
        "score":       score,
        "reason":      reason,
        "distance_km": round(distance_km, 1),
    }
 
 
# ── Quick test ─────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    sys.path.append("E:\\fraud-detection")
    from transaction_generator import sita_fraud_scenario, sita_normal_scenario, borderline_scenario
 
    print("=== SITA FRAUD TRANSACTION ===")
    result = geo_agent(sita_fraud_scenario())
    for key, value in result.items():
        print(f"  {key}: {value}")
 
    print("\n=== SITA NORMAL TRANSACTION ===")
    result = geo_agent(sita_normal_scenario())
    for key, value in result.items():
        print(f"  {key}: {value}")
 
    print("\n=== BORDERLINE TRANSACTION ===")
    result = geo_agent(borderline_scenario())
    for key, value in result.items():
        print(f"  {key}: {value}")