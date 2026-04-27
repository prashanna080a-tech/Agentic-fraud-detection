# 🛡️ FraudShield — Agentic Fraud Detection Framework

> Track B — Security & Fraud | Multi-agent ML system for real-time transaction fraud detection

---

## 🎯 Overview

FraudShield is a multi-agent fraud detection system that checks every transaction through three specialized ML agents, synthesizes verdicts through a context-aware orchestrator, and triggers dual-path OTP verification when fraud is suspected.

**The core scenario it solves:**
> Sita's account shows a NRs 85,000 eSewa transfer to an unfamiliar merchant at 2:14 AM — unusual for her pattern of daytime grocery payments. The velocity agent flags high frequency; the geo agent detects a new device 218km away while her phone is in Kathmandu. The synthesis agent weighs these signals and decides: **BLOCK**.

---

## 🏗️ Architecture

```
Transaction Input
       │
       ▼
┌──────────────────────────────────────────┐
│           Message Bus (Queue)             │
└──────┬───────────────┬───────────────────┘
       │               │               │
       ▼               ▼               ▼
┌──────────┐   ┌──────────┐   ┌──────────────┐
│ Velocity │   │   Geo    │   │   Behavior   │
│  Agent   │   │  Agent   │   │    Agent     │
│          │   │          │   │              │
│ • Redis  │   │Haversine │   │Isolation     │
│ counters │   │distance  │   │Forest + Rules│
│ • Daily  │   │• Impossible   • Amount     │
│   spend  │   │  travel  │   │• Hour       │
│ • Hour   │   │  detect  │   │• Merchant   │
└────┬─────┘   └────┬─────┘   └──────┬───────┘
     │              │                │
     └──────────────┴────────────────┘
                    │
                    ▼
     ┌──────────────────────────────┐
     │   Context-Aware Orchestrator  │
     │                              │
     │  Weights by transaction type:│
     │  • Remittance: geo=45%       │
     │  • POS: velocity=40%         │
     │  • QR: behavior=45%          │
     └──────────────┬───────────────┘
                    │
          ┌─────────┴──────────┐
          │                    │
     score≥0.75           score≥0.35
          │                    │
          ▼                    ▼
      🚫 BLOCK          ⚠️ Dual OTP
                        SMS + Email
                             │
                        both fail?
                             │
                             ▼
                         🚫 BLOCK
```

---

## 🤖 Agents

### 1. Velocity Agent
Tracks transaction frequency and daily spend using **Redis** counters with automatic expiry.
- Frequency: transactions per 5-minute window
- Daily spend: rolling 24-hour total
- Off-hours detection: midnight–5 AM flagged

### 2. Geo Agent
Detects impossible travel using the **Haversine formula** on real GPS coordinates.
- 0–10km → score 0.1 (same area, normal)
- 10–50km → score 0.3 (nearby, slightly unusual)
- 50–150km → score 0.6 (different region, suspicious)
- 150km+ → score 0.95 (impossible travel, very high risk)

### 3. Behavior Agent
Combines **Isolation Forest** (unsupervised ML anomaly detection) with rule-based checks.
- Trained on 200 synthetic normal transactions per user
- Checks amount vs historical average
- Validates transaction hour against user's usual pattern
- Verifies merchant against known merchant list
- **Cold-start handling**: new users compared against population averages

---

## 🧠 Orchestrator

Context-aware weighted voting — transaction type determines model weights:

| Type | Velocity | Geo | Behavior |
|------|----------|-----|----------|
| Remittance (P2P) | 20% | 45% | 35% |
| POS (card swipe) | 40% | 30% | 30% |
| QR payment | 25% | 30% | 45% |

**Decision thresholds:**
- Score ≥ 0.75 → 🚫 BLOCK instantly
- Score 0.35–0.75 → ⚠️ OTP challenge
- Score < 0.35 → ✅ PASS

---

## 🔐 Security: Dual-Path OTP

Addresses SIM-swap attacks (Challenge 4):
- **SMS OTP** → sent via Twilio to user's phone
- **Email OTP** → sent via Gmail SMTP to user's email
- Both must be confirmed within 5 minutes
- If SMS is compromised (SIM-swap) → Email OTP still secure
- If both channels fail → auto-escalate to BLOCK

---

## 🎯 Key Challenges Addressed

**1. False positives (legitimate users blocked)**
Three-tier decision system means borderline transactions get OTP challenged instead of blocked outright. Only score ≥ 0.75 results in an immediate block.

**2. Context-aware synthesis**
Orchestrator changes agent weights based on transaction type. A remittance transaction weights geo 45% because wire fraud involves location spoofing. A POS transaction weights velocity 40% because card skimmers do rapid charges.

**3. Cold-start problem**
New users with no behavioral history are compared against population averages (NRs 2,000 avg, 7 AM–10 PM hours) rather than being blocked outright.

**4. SIM-swap attacks**
Dual-path OTP requires both SMS and Email confirmation. SIM-swap compromises only the phone channel — email remains secure. Failed SMS alone does not approve the transaction.

---

## 🚀 How to Run

### Prerequisites
- Python 3.11+ (Anaconda)
- Redis running on port 6379
- Twilio account (free trial)
- Gmail with App Password enabled

### Setup
```bash
git clone https://github.com/yourusername/fraud-detection
cd fraud-detection
pip install redis flask twilio python-dotenv haversine scikit-learn numpy
```

### Configure credentials
Create `.env` file:
```
TWILIO_SID=your_twilio_sid
TWILIO_TOKEN=your_twilio_token
TWILIO_PHONE=+1xxxxxxxxxx
EMAIL_FROM=yourgmail@gmail.com
EMAIL_PASSWORD=your_app_password
```

### Start Redis
```bash
cd E:\Redis
redis-server
```

### Run the API
```bash
python app.py
```

Open browser: `http://localhost:5000`

### Test via API
```bash
curl -X POST http://localhost:5000/transaction \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "sita_001",
    "amount": 85000,
    "merchant": "unfamiliar_merchant_xyz",
    "device_location": [26.8065, 87.2846],
    "account_location": [27.7172, 85.3240],
    "hour": 2,
    "transaction_type": "remittance"
  }'
```

---

## 📊 Test Scenarios

| Scenario | Amount | Hour | Type | Expected |
|----------|--------|------|------|----------|
| Sita fraud | NRs 85,000 | 2 AM | Remittance | 🚫 BLOCK |
| Sita normal | NRs 548 | 4 PM | POS | ✅ PASS |
| Ram borderline | NRs 12,000 | 9 PM | QR | ⚠️ OTP |

---

## 🛠️ Tech Stack

| Tool | Purpose |
|------|---------|
| Python | Core language |
| Redis | Velocity counter cache |
| Flask | REST API + Dashboard |
| scikit-learn | Isolation Forest anomaly detection |
| Haversine | GPS distance calculation |
| Twilio | SMS OTP delivery |
| Gmail SMTP | Email OTP delivery |

---

## 📈 What I'd Add With More Time

- **Apache Kafka** — replace Python queue with real distributed message bus
- **Neo4j Graph Agent** — detect account linkage rings using Graph Neural Networks
- **LSTM sequence model** — learn transaction sequences instead of point-in-time features
- **MLflow** — experiment tracking and model versioning
- **Docker** — containerize each agent as independent microservice
- **Real eSewa API** — integrate with actual payment gateway webhooks
- **Model retraining pipeline** — continuously update Isolation Forest as fraud patterns shift

---

## 👨‍💻 Author
Prabhat Amgain
Built for the Agentic Fraud Detection Framework Hackathon — Track B: Security & Fraud