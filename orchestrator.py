import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

import sys
import time
import random
import smtplib
import redis
import threading
from email.mime.text import MIMEText
from dotenv import load_dotenv

load_dotenv()
sys.path.append("E:\\fraud-detection")

from agents.velocity_agent import velocity_agent
from agents.geo_agent import geo_agent
from agents.behavior_agent import behavior_agent
from agents.lstm_agent import lstm_agent, get_lstm_model
from neo4j_graph_agent import neo4j_graph_agent

# ── Redis ─────────────────────────────────────────────────────────────────────
r = redis.Redis(host='localhost', port=6379, decode_responses=True)

# ── Load ML models once at startup ───────────────────────────────────────────
print("Loading models...")
LSTM_MODEL = get_lstm_model()
print("All models ready!\n")

# ── OTP ───────────────────────────────────────────────────────────────────────
OTP_STORE = {}

def generate_otp():
    return str(random.randint(100000, 999999))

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

def send_email_otp(email, otp):
    try:
        msg            = MIMEText(f"Your FraudShield OTP is: {otp}\n\nValid for 5 minutes. Do not share.")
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

def trigger_dual_otp(user_id, profile):
    otp_sms   = generate_otp()
    otp_email = generate_otp()
    OTP_STORE[user_id] = {
        "sms_otp":    otp_sms,
        "email_otp":  otp_email,
        "created_at": time.time(),
        "expires_in": 300,
    }
    phone = profile.get("phone", "")
    email = profile.get("email", "")

    def send_async():
        if phone: send_sms_otp(phone, otp_sms)
        if email: send_email_otp(email, otp_email)

    threading.Thread(target=send_async, daemon=True).start()
    print("  [OTP] Sending via SMS + Email in background...")
    return "OTP", "OTP sent via SMS + Email"


# ── Context-aware weights (5 agents) ─────────────────────────────────────────
def get_weights(transaction_type):
    weights = {
        #                velocity  geo    behavior  graph  lstm
        "remittance": {"velocity": 0.10, "geo": 0.30, "behavior": 0.20, "graph": 0.20, "lstm": 0.20},
        "POS":        {"velocity": 0.25, "geo": 0.25, "behavior": 0.20, "graph": 0.10, "lstm": 0.20},
        "QR":         {"velocity": 0.30, "geo": 0.15, "behavior": 0.20, "graph": 0.15, "lstm": 0.20},
        "default":    {"velocity": 0.15, "geo": 0.25, "behavior": 0.20, "graph": 0.20, "lstm": 0.20},
    }
    return weights.get(transaction_type, weights["default"])


# ── Seed Redis on first transaction ──────────────────────────────────────────
def seed_redis(transaction):
    user_id = transaction["user_id"]
    acc_loc = transaction["account_location"]
    last_ts = transaction.get("last_transaction_timestamp", "")
    device  = transaction.get("device_id", "unknown")
    if not r.get(f"last_location:{user_id}"):
        r.set(f"last_location:{user_id}", f"{acc_loc[0]},{acc_loc[1]}")
        r.set(f"last_timestamp:{user_id}", last_ts)
        r.set(f"last_device:{user_id}",    device)


# ── Main Orchestrator ─────────────────────────────────────────────────────────
def orchestrate(transaction):
    start_time       = time.time()
    user_id          = transaction["user_id"]
    transaction_type = transaction.get("transaction_type", "default")

    print(f"\n{'='*65}")
    print(f"TRANSACTION  : {user_id} | NRs {transaction['amount']} | Hour {transaction['hour']}")
    print(f"Merchant     : {transaction['merchant']}")
    print(f"Device       : {transaction.get('device_id', 'unknown')}")
    print(f"Type         : {transaction_type}")
    print(f"{'='*65}")

    seed_redis(transaction)

    # ── Run all 5 agents ──────────────────────────────────────────────────────
    v_result = velocity_agent(transaction)
    g_result = geo_agent(transaction)
    b_result = behavior_agent(transaction)
    n_result = neo4j_graph_agent(transaction)   # ← real Neo4j now
    l_result = lstm_agent(transaction, LSTM_MODEL)

    for res in [v_result, g_result, b_result, n_result, l_result]:
        print(f"\n  [{res['agent'].upper()} AGENT] score={res['score']} | {res['reason']}")

    # ── Weighted scoring ──────────────────────────────────────────────────────
    weights = get_weights(transaction_type)
    combined_score = (
        v_result["score"] * weights["velocity"] +
        g_result["score"] * weights["geo"]      +
        b_result["score"] * weights["behavior"] +
        n_result["score"] * weights["graph"]    +
        l_result["score"] * weights["lstm"]
    )

    print(f"\n  Weights : {' | '.join([f'{k}={v}' for k, v in weights.items()])}")
    print(f"  Combined score: {round(combined_score, 2)}")

    # ── Decision ──────────────────────────────────────────────────────────────
    from user_profiles import USER_PROFILES
    profile = USER_PROFILES.get(user_id, {})

    if combined_score >= 0.75:
        decision = "BLOCK"
        message  = "Transaction blocked — high fraud risk detected"
    elif combined_score >= 0.35:
        decision, message = trigger_dual_otp(user_id, profile)
    else:
        decision = "PASS"
        message  = "Transaction approved"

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
            "graph":    n_result["score"],
            "lstm":     l_result["score"],
        },
        "weights":    weights,
        "latency_ms": latency_ms,
    }


# ── Quick test ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    from transaction_generator import (
        sita_fraud_scenario,
        sita_normal_scenario,
        borderline_scenario,
        you_pokhara_to_gorkha,
    )

    r.flushall()
    print("Redis flushed\n")

    print("\n\n🔴 SCENARIO 1: SITA FRAUD (remittance)")
    txn = sita_fraud_scenario()
    txn["transaction_type"] = "remittance"
    orchestrate(txn)

    r.flushall()

    print("\n\n🟢 SCENARIO 2: SITA NORMAL (POS)")
    txn = sita_normal_scenario()
    txn["transaction_type"] = "POS"
    orchestrate(txn)

    r.flushall()

    print("\n\n🟡 SCENARIO 3: BORDERLINE (QR)")
    txn = borderline_scenario()
    txn["transaction_type"] = "QR"
    orchestrate(txn)

    r.flushall()

    print("\n\n🟢 SCENARIO 4: POKHARA → GORKHA (POS)")
    txn = you_pokhara_to_gorkha()
    txn["transaction_type"] = "POS"
    orchestrate(txn)

    print("\nWaiting for background OTP threads...")
    time.sleep(8)
    print("Done!")