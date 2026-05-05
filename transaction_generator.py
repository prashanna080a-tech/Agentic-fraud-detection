import random
from datetime import datetime, timedelta


def make_transaction(
    user_id,
    amount,
    merchant,
    device_location,
    account_location,
    hour=None,
    device_id=None,
    last_transaction_location=None,
    last_transaction_timestamp=None,
):
    now = datetime.now().replace(hour=hour if hour is not None else datetime.now().hour,
                                  minute=14, second=0, microsecond=0)

    # Default last transaction to 30 days ago at same location (safe baseline)
    if last_transaction_timestamp is None:
        last_transaction_timestamp = (now - timedelta(days=30)).isoformat()
    if last_transaction_location is None:
        last_transaction_location = account_location

    return {
        "user_id":                    user_id,
        "amount":                     amount,
        "merchant":                   merchant,
        "device_location":            device_location,
        "account_location":           account_location,
        "timestamp":                  now.isoformat(),
        "hour":                       hour if hour is not None else datetime.now().hour,
        "device_id":                  device_id or "unknown-device",
        "last_transaction_location":  last_transaction_location,
        "last_transaction_timestamp": last_transaction_timestamp,
    }


# ── Scenarios ──────────────────────────────────────────────────────────────────

def sita_fraud_scenario():
    """
    NRs 85,000 at 2:14 AM — device in Dharan, last txn 4 min ago in Kathmandu.
    Speed = 218km / 0.067hrs = 3,254 km/hr → impossible
    Also: unknown device + unknown merchant
    """
    now = datetime.now().replace(hour=2, minute=14, second=0, microsecond=0)
    last_time = (now - timedelta(minutes=4)).isoformat()

    return make_transaction(
        user_id                   = "sita_001",
        amount                    = 85000,
        merchant                  = "unfamiliar_merchant_xyz",
        device_location           = (26.8065, 87.2846),   # Dharan
        account_location          = (27.7172, 85.3240),   # Kathmandu
        hour                      = 2,
        device_id                 = "Windows-Chrome-Unknown",  # unknown device
        last_transaction_location = (27.7172, 85.3240),   # last txn in Kathmandu
        last_transaction_timestamp= last_time,             # 4 minutes ago
    )


def sita_normal_scenario():
    """
    Small grocery payment during daytime, same location, same device.
    Speed = 0 km/hr (same location) → legitimate
    """
    now = datetime.now().replace(hour=random.randint(9, 18), minute=0)
    last_time = (now - timedelta(hours=2)).isoformat()

    return make_transaction(
        user_id                   = "sita_001",
        amount                    = random.randint(200, 1500),
        merchant                  = "bhatbhateni_superstore",
        device_location           = (27.7172, 85.3240),   # Kathmandu
        account_location          = (27.7172, 85.3240),   # Kathmandu
        hour                      = random.randint(9, 18),
        device_id                 = "iPhone-Safari-iOS17",  # known device
        last_transaction_location = (27.7172, 85.3240),   # same location
        last_transaction_timestamp= last_time,
    )


def borderline_scenario():
    """
    Ram pays from Lalitpur (near Kathmandu) in the evening.
    Speed = legitimate (6.5km, 3 hrs apart)
    But: unknown merchant + amount exceeds usual max
    """
    now = datetime.now().replace(hour=21, minute=0)
    last_time = (now - timedelta(hours=3)).isoformat()

    return make_transaction(
        user_id                   = "ram_002",
        amount                    = 12000,
        merchant                  = "unknown_online_store",
        device_location           = (27.6588, 85.3247),   # Lalitpur
        account_location          = (27.7172, 85.3240),   # Kathmandu
        hour                      = 21,
        device_id                 = "Android-Chrome-Samsung",  # unknown device
        last_transaction_location = (27.7172, 85.3240),   # Kathmandu
        last_transaction_timestamp= last_time,
    )


def you_pokhara_to_gorkha():
    """
    You made payment in Pokhara at 6PM, now paying from Gorkha at 9PM.
    Speed = 60km / 3hrs = 20 km/hr → legitimate travel ✅
    """
    now = datetime.now().replace(hour=21, minute=0)
    last_time = (now - timedelta(hours=3)).isoformat()

    return make_transaction(
        user_id                   = "ram_002",
        amount                    = 500,
        merchant                  = "gorkha_restaurant",
        device_location           = (28.3974, 84.4796),   # Gorkha
        account_location          = (27.7172, 85.3240),   # Kathmandu (registered)
        hour                      = 21,
        device_id                 = "Android-Chrome-Samsung",
        last_transaction_location = (28.2096, 83.9856),   # Pokhara (last txn)
        last_transaction_timestamp= last_time,             # 3 hours ago
    )


# ── Quick test ─────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    scenarios = [
        ("SITA FRAUD",           sita_fraud_scenario()),
        ("SITA NORMAL",          sita_normal_scenario()),
        ("BORDERLINE",           borderline_scenario()),
        ("YOU: POKHARA→GORKHA",  you_pokhara_to_gorkha()),
    ]

    for name, txn in scenarios:
        print(f"\n=== {name} ===")
        for k, v in txn.items():
            print(f"  {k}: {v}")