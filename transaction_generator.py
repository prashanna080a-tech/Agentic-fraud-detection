import random
import time
from datetime import datetime
 
# ─── Transaction builder ───────────────────────────────────────────────────────
 
def make_transaction(
    user_id,
    amount,
    merchant,
    device_location,   # (lat, lon) where the device/login came from
    account_location,  # (lat, lon) where the user normally is
    hour=None,         # 0–23, defaults to current hour
):
    return {
        "user_id":          user_id,
        "amount":           amount,
        "merchant":         merchant,
        "device_location":  device_location,
        "account_location": account_location,
        "timestamp":        datetime.now().isoformat(),
        "hour":             hour if hour is not None else datetime.now().hour,
    }
 
 
# ─── Pre-built scenarios ───────────────────────────────────────────────────────
 
def sita_fraud_scenario():
    """
    The exact scenario from the hackathon brief:
    NRs 85,000 eSewa transfer at 2:14 AM to an unfamiliar merchant.
    Device detected in Dharan while Sita's phone is in Kathmandu.
    """
    return make_transaction(
        user_id          = "sita_001",
        amount           = 85000,
        merchant         = "unfamiliar_merchant_xyz",
        device_location  = (26.8065, 87.2846),   # Dharan
        account_location = (27.7172, 85.3240),   # Kathmandu
        hour             = 2,                     # 2:14 AM
    )
 
 
def sita_normal_scenario():
    """
    Sita's typical transaction: small grocery payment during the day
    from her usual location in Kathmandu.
    """
    return make_transaction(
        user_id          = "sita_001",
        amount           = random.randint(200, 1500),
        merchant         = "bhatbhateni_superstore",
        device_location  = (27.7172, 85.3240),   # Kathmandu (same as account)
        account_location = (27.7172, 85.3240),   # Kathmandu
        hour             = random.randint(9, 18), # daytime
    )
 
 
def borderline_scenario():
    """
    A transaction that is suspicious but not clear-cut:
    slightly unusual amount, evening hour, minor location shift.
    Orchestrator should trigger OTP.
    """
    return make_transaction(
        user_id          = "ram_002",
        amount           = 12000,
        merchant         = "unknown_online_store",
        device_location  = (27.6588, 85.3247),   # Lalitpur (near Kathmandu)
        account_location = (27.7172, 85.3240),   # Kathmandu
        hour             = 21,                    # 9 PM
    )
 
 
# ─── Quick test ───────────────────────────────────────────────────────────────
 
if __name__ == "__main__":
    print("=== SITA FRAUD SCENARIO ===")
    fraud = sita_fraud_scenario()
    for key, value in fraud.items():
        print(f"  {key}: {value}")
 
    print("\n=== SITA NORMAL SCENARIO ===")
    normal = sita_normal_scenario()
    for key, value in normal.items():
        print(f"  {key}: {value}")
 
    print("\n=== BORDERLINE SCENARIO ===")
    borderline = borderline_scenario()
    for key, value in borderline.items():
        print(f"  {key}: {value}")
 
    print("\nTransaction generator working!")