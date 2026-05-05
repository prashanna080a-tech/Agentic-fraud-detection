from haversine import haversine, Unit
from datetime import datetime
import redis

r = redis.Redis(host='localhost', port=6379, decode_responses=True)


def geo_agent(transaction):
    user_id          = transaction["user_id"]
    device_location  = transaction["device_location"]
    account_location = transaction["account_location"]
    current_time     = transaction.get("timestamp")
    current_device   = transaction.get("device_id", "unknown")

    # ── 1. Get last location + timestamp + device from Redis ──────────────────
    # Velocity agent stored these on the previous transaction
    last_location_str = r.get(f"last_location:{user_id}")
    last_timestamp    = r.get(f"last_timestamp:{user_id}")
    last_device       = r.get(f"last_device:{user_id}")

    # Parse last location from "lat,lon" string
    if last_location_str:
        lat, lon       = map(float, last_location_str.split(","))
        last_location  = (lat, lon)
    else:
        last_location  = account_location  # fallback to registered location

    # ── 2. Calculate distance from last location ──────────────────────────────
    distance_km = haversine(last_location, device_location, unit=Unit.KILOMETERS)

    # ── 3. Calculate travel speed ─────────────────────────────────────────────
    speed_kmh    = None
    speed_reason = ""

    if current_time and last_timestamp:
        try:
            t_current     = datetime.fromisoformat(current_time)
            t_last        = datetime.fromisoformat(last_timestamp)
            hours_elapsed = abs((t_current - t_last).total_seconds()) / 3600

            if hours_elapsed > 0:
                speed_kmh = distance_km / hours_elapsed

                if speed_kmh > 900:
                    location_score = 0.98
                    speed_reason   = f"{round(speed_kmh)}km/h — faster than a plane, impossible"
                elif speed_kmh > 300:
                    location_score = 0.80
                    speed_reason   = f"{round(speed_kmh)}km/h — requires flight, very suspicious"
                elif speed_kmh > 120:
                    location_score = 0.50
                    speed_reason   = f"{round(speed_kmh)}km/h — faster than Nepal road travel"
                else:
                    location_score = 0.05
                    speed_reason   = f"{round(speed_kmh)}km/h — legitimate travel speed"
            else:
                # Zero time gap — simultaneous location in two places
                location_score = 0.98
                speed_reason   = "Simultaneous transaction from different location — impossible"

        except Exception:
            location_score, speed_reason = distance_only_score(distance_km)
    else:
        location_score, speed_reason = distance_only_score(distance_km)

    # ── 4. Device fingerprint check ───────────────────────────────────────────
    # If device changed AND location changed → extra suspicious
    # Catches nearby fraud that speed check misses
    device_score  = 0.0
    device_reason = ""

    if last_device and last_device != "unknown":
        if current_device != last_device:
            if distance_km > 5:
                # New device + significant location change = very suspicious
                device_score  = 0.4
                device_reason = f"New device '{current_device}' (was '{last_device}') + location changed {round(distance_km,1)}km"
            else:
                # New device but same location — could be legitimate device switch
                device_score  = 0.2
                device_reason = f"New device '{current_device}' (was '{last_device}') — same location"
        else:
            device_reason = f"Same device '{current_device}' — normal"

    # ── 5. Combined score ─────────────────────────────────────────────────────
    final_score = min(1.0, location_score + device_score)

    return {
        "agent":         "geo",
        "score":         round(final_score, 2),
        "reason":        f"{speed_reason} | {device_reason}",
        "distance_km":   round(distance_km, 1),
        "speed_kmh":     round(speed_kmh, 1) if speed_kmh else None,
        "device_change": current_device != last_device if last_device else False,
    }


def distance_only_score(distance_km):
    """Fallback when no timestamp available"""
    if distance_km <= 10:
        return 0.1, f"{round(distance_km,1)}km — same area, normal"
    elif distance_km <= 50:
        return 0.3, f"{round(distance_km,1)}km — nearby, slightly unusual"
    elif distance_km <= 150:
        return 0.6, f"{round(distance_km,1)}km — different region, suspicious"
    else:
        return 0.95, f"{round(distance_km,1)}km — far away, no timestamp to verify"


if __name__ == "__main__":
    import sys
    sys.path.append("E:\\fraud-detection")
    from transaction_generator import (
        sita_fraud_scenario,
        sita_normal_scenario,
        borderline_scenario,
        you_pokhara_to_gorkha,
    )
    from agents.velocity_agent import velocity_agent

    scenarios = [
        ("SITA FRAUD",          sita_fraud_scenario()),
        ("SITA NORMAL",         sita_normal_scenario()),
        ("BORDERLINE",          borderline_scenario()),
        ("POKHARA → GORKHA",    you_pokhara_to_gorkha()),
    ]

    for name, txn in scenarios:
        # Run velocity first so Redis has last location stored
        velocity_agent(txn)
        print(f"\n=== {name} ===")
        result = geo_agent(txn)
        for k, v in result.items(): print(f"  {k}: {v}")