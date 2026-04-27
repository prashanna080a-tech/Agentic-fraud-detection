import sys
import time
import random
import smtplib
import os
from email.mime.text import MIMEText
from dotenv import load_dotenv
import warnings
warnings.filterwarnings("ignore")
load_dotenv()

sys.path.append("E:\\fraud-detection")

from agents.velocity_agent import velocity_agent
from agents.geo_agent import geo_agent
from agents.behavior_agent import behavior_agent

# ── OTP Storage (in-memory for demo) ─────────────────────────────────────────
# In production this would be Redis with expiry
OTP_STORE = {}


def generate_otp():
    return str(random.randint(100000, 999999))


# ── SMS OTP via Twilio ────────────────────────────────────────────────────────
def send_sms_otp(phone, otp):
    try:
        from twilio.rest import Client
        client = Client(os.getenv("TWILIO_SID"), os.getenv("TWILIO_TOKEN"))
        client.messages.create(
            body=f"[FraudShield] Your OTP is {otp}. Valid for 5 minutes. Do not share.",
            from_=os.getenv("TWILIO_PHONE"),
            to=phone
        )
        print(f"  [SMS OTP] Sent to {phone}")
        return True
    except Exception as e:
        print(f"  [SMS OTP] Failed: {e}")
        return False


# ── Email OTP via SMTP ────────────────────────────────────────────────────────
def send_email_otp(email, otp):
    try:
        msg = MIMEText(
            f"Your FraudShield OTP is: {otp}\n\nValid for 5 minutes. Do not share this code."
        )
        msg["Subject"] = f"[FraudShield] OTP Verification - {otp}"
        msg["From"]    = os.getenv("EMAIL_FROM")
        msg["To"]      = email

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(os.getenv("EMAIL_FROM"), os.getenv("EMAIL_PASSWORD"))
            server.send_message(msg)

        print(f"  [Email OTP] Sent to {email}")
        return True
    except Exception as e:
        print(f"  [Email OTP] Failed: {e}")
        return False


# ── Dual-path OTP ─────────────────────────────────────────────────────────────
# Challenge 4: SIM-swap attacks compromise SMS
# Solution: require BOTH SMS + Email OTP confirmation
# If SMS fails → rely on email only
# If both fail → auto BLOCK (escalate)

def trigger_dual_otp(user_id, profile):
    otp_sms   = generate_otp()
    otp_email = generate_otp()

    # Store both OTPs
    OTP_STORE[user_id] = {
        "sms_otp":   otp_sms,
        "email_otp": otp_email,
        "created_at": time.time(),
        "expires_in": 300,  # 5 minutes
    }

    phone = profile.get("phone", "")
    email = profile.get("email", "")

    sms_sent   = send_sms_otp(phone, otp_sms)   if phone else False
    email_sent = send_email_otp(email, otp_email) if email else False

    if not sms_sent and not email_sent:
        # Both channels failed — escalate to BLOCK
        print("  [OTP] Both channels failed — escalating to BLOCK")
        return "BLOCK", "Both OTP channels failed — transaction blocked for safety"

    channels = []
    if sms_sent:   channels.append("SMS")
    if email_sent: channels.append("Email")

    return "OTP", f"OTP sent via {' + '.join(channels)}"


# ── Context-aware weights ─────────────────────────────────────────────────────
# Challenge 2: synthesis agent must adapt weights by transaction type
# remittance (P2P) → geo + behavior more important
# POS (card swipe) → velocity more important
# QR payment       → behavior most important

def get_weights(transaction_type):
    weights = {
        "remittance": {"velocity": 0.20, "geo": 0.45, "behavior": 0.35},
        "POS":        {"velocity": 0.40, "geo": 0.30, "behavior": 0.30},
        "QR":         {"velocity": 0.25, "geo": 0.30, "behavior": 0.45},
        "default":    {"velocity": 0.25, "geo": 0.40, "behavior": 0.35},
    }
    return weights.get(transaction_type, weights["default"])


# ── Main Orchestrator ─────────────────────────────────────────────────────────
def orchestrate(transaction):
    start_time = time.time()

    user_id          = transaction["user_id"]
    transaction_type = transaction.get("transaction_type", "default")

    print(f"\n{'='*65}")
    print(f"TRANSACTION  : {user_id} | NRs {transaction['amount']} | Hour {transaction['hour']}")
    print(f"Merchant     : {transaction['merchant']}")
    print(f"Type         : {transaction_type}")
    print(f"{'='*65}")

    # ── Run all 3 agents ──────────────────────────────────────────────────────
    v_result = velocity_agent(transaction)
    g_result = geo_agent(transaction)
    b_result = behavior_agent(transaction)

    for r in [v_result, g_result, b_result]:
        print(f"\n  [{r['agent'].upper()} AGENT] score={r['score']} | {r['reason']}")

    # ── Context-aware weighted scoring ───────────────────────────────────────
    weights = get_weights(transaction_type)
    combined_score = (
        v_result["score"] * weights["velocity"] +
        g_result["score"] * weights["geo"] +
        b_result["score"] * weights["behavior"]
    )

    print(f"\n  Weights used  : velocity={weights['velocity']} | geo={weights['geo']} | behavior={weights['behavior']}")
    print(f"  Combined score: {round(combined_score, 2)}")

    # ── Decision ──────────────────────────────────────────────────────────────
    # Challenge 1: minimize false positives
    # We use 3 tiers — only very high scores get blocked outright

    from user_profiles import USER_PROFILES  # load profiles for OTP
    profile = USER_PROFILES.get(user_id, {})

    if combined_score >= 0.75:
        decision = "BLOCK"
        message  = "Transaction blocked — high fraud risk detected"

    elif combined_score >= 0.35:
        decision, message = trigger_dual_otp(user_id, profile)

    else:
        decision = "PASS"
        message  = "Transaction approved"

    # ── Latency measurement ───────────────────────────────────────────────────
    latency_ms = round((time.time() - start_time) * 1000, 1)

    print(f"\n{'─'*65}")
    print(f"  DECISION : {'🚫 BLOCK' if decision == 'BLOCK' else '⚠️  OTP' if decision == 'OTP' else '✅ PASS'}")
    print(f"  MESSAGE  : {message}")
    print(f"  LATENCY  : {latency_ms}ms  (target: <800ms)")
    print(f"{'─'*65}\n")

    return {
        "decision":       decision,
        "message":        message,
        "combined_score": round(combined_score, 2),
        "agent_scores": {
            "velocity": v_result["score"],
            "geo":      g_result["score"],
            "behavior": b_result["score"],
        },
        "weights":        weights,
        "latency_ms":     latency_ms,
    }


# ── Quick test ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    from transaction_generator import sita_fraud_scenario, sita_normal_scenario, borderline_scenario

    print("\n\n🔴 SCENARIO 1: SITA FRAUD (remittance)")
    txn = sita_fraud_scenario()
    txn["transaction_type"] = "remittance"
    orchestrate(txn)

    print("\n\n🟢 SCENARIO 2: SITA NORMAL (POS)")
    txn = sita_normal_scenario()
    txn["transaction_type"] = "POS"
    orchestrate(txn)

    print("\n\n🟡 SCENARIO 3: BORDERLINE (QR)")
    txn = borderline_scenario()
    txn["transaction_type"] = "QR"
    orchestrate(txn)