# 🛡️ FraudShield — Agentic Fraud Detection Framework

> Track B — Security & Fraud | Multi-agent ML system for real-time transaction fraud detection

---

## 🎯 Overview

FraudShield is a production-architecture multi-agent fraud detection system that checks every transaction through **5 specialized ML agents**, synthesizes verdicts through a **context-aware orchestrator**, and triggers **dual-path OTP verification** when fraud is suspected.

**The scenario it solves:**
> Sita's account shows a NRs 85,000 eSewa transfer to an unfamiliar merchant at 2:14 AM. Her device is detected in Dharan while her phone is in Kathmandu. The system detects impossible travel at 3,254 km/hr, flags the account as connected to 2 known fraud accounts via shared device, and issues an immediate **BLOCK** in 31ms.

---

## 🏗️ Architecture

```
eSewa Transaction
      │
      ▼
Apache Kafka (topic: "transactions")
      │
      ▼
Synthesis Orchestrator
      │
      ├──────────────────────────────────────────┐
      │           │           │          │        │
      ▼           ▼           ▼          ▼        ▼
  Velocity      Geo       Behavior    Graph     LSTM
   Agent       Agent       Agent      Agent     Agent
  (Redis)   (Haversine) (Isolation   (GCN +   (PyTorch
                          Forest)    Neo4j)    seq[5])
      │           │           │          │        │
      └───────────────────────────────────────────┘
                            │
                    Weighted scoring
                    (type-aware weights)
                            │
              ┌─────────────┼─────────────┐
              ▼             ▼             ▼
           BLOCK           OTP           PASS
                      SMS + Email
                      dual-path
```

---

## 🤖 Five Specialized Agents

### 1. Velocity Agent (`agents/velocity_agent.py`)
- Redis `INCR` with `EXPIRE` for sliding-window transaction counting
- Tracks: frequency per 5 minutes, daily spend, off-hours (midnight–5 AM)
- Also stores `last_location`, `last_timestamp`, `last_device` in Redis for geo agent

### 2. Geo Agent (`agents/geo_agent.py`)
- **Travel speed detection** — Haversine formula + timestamp delta = km/hr
- Sita: 218km in 4 minutes = 3,254 km/hr → impossible → score 0.98
- Pokhara→Gorkha: 60km in 3 hours = 20 km/hr → legitimate → score 0.05
- Device fingerprint change detection for same-area fraud

### 3. Behavior Agent (`agents/behavior_agent.py`)
- **Isolation Forest** (scikit-learn) trained on 200 synthetic normal transactions per user
- Rule checks: amount vs avg, hour vs usual window, merchant familiarity, device familiarity
- **Cold-start handling**: new users compared against population averages (NRs 2,000, 7AM–10PM)

### 4. Graph Agent (`neo4j_graph_agent.py`)
- **Neo4j** live graph database — Account, Device, Merchant nodes + edges
- Cypher query traverses shared device/merchant connections to find fraud ring members
- Real-time graph update: every transaction adds new nodes and edges
- GCN model (PyTorch Geometric) for deep neighborhood scoring

### 5. LSTM Agent (`agents/lstm_agent.py`)
- **PyTorch LSTM** — 2-layer, hidden dim=32, sequence length=5
- Input: last 5 transactions as `[normalized_amount, normalized_hour, merchant_familiarity]`
- Trained on 2,000 synthetic sequences; fraud = normal history + anomalous final transaction
- Catches behavioral shifts that point-in-time models miss

---

## 🧠 Synthesis Orchestrator

Context-aware weighted voting — transaction type determines model weights:

| Type | Velocity | Geo | Behavior | Graph | LSTM |
|------|----------|-----|----------|-------|------|
| Remittance (P2P) | 0.10 | 0.30 | 0.20 | 0.20 | 0.20 |
| POS (card swipe) | 0.25 | 0.25 | 0.20 | 0.10 | 0.20 |
| QR payment | 0.30 | 0.15 | 0.20 | 0.15 | 0.20 |

**Decision thresholds:**
- Score ≥ 0.75 → 🚫 BLOCK instantly
- Score 0.35–0.75 → ⚠️ OTP challenge
- Score < 0.35 → ✅ PASS

---

## 🔐 Dual-Path OTP Interlock

Addresses SIM-swap attacks:
- **SMS OTP** via Twilio (Sparrow SMS in production)
- **Email OTP** via Gmail SMTP
- Both run in a **background thread** — API responds in ~35ms, OTP delivers seconds later
- Both must confirm within 5 minutes
- If either channel fails → escalate to BLOCK

---

## 📊 Test Results

| Scenario | Velocity | Geo | Behavior | Graph | LSTM | Combined | Decision | Latency |
|----------|----------|-----|----------|-------|------|----------|----------|---------|
| Sita fraud (remittance) | 0.49 | 0.98 | 0.76 | 0.90 | 0.68 | **0.76** | 🚫 BLOCK | 31ms |
| Sita normal (POS) | 0.10 | 0.05 | 0.17 | 0.05 | 0.03 | **0.08** | ✅ PASS | 22ms |
| Ram borderline (QR) | 0.10 | 0.98 | 0.59 | 0.05 | 0.08 | **0.38** | ⚠️ OTP | 39ms |
| Pokhara→Gorkha (POS) | 0.10 | 0.05 | 0.38 | 0.05 | 0.05 | **0.14** | ✅ PASS | 26ms |

All results well under 800ms latency target ✅

---

## 🚀 How to Run

### Prerequisites
- Python 3.11+ (Anaconda)
- Redis on port 6379
- Apache Kafka on port 9092
- Neo4j Desktop running on port 7687
- Twilio account + Gmail app password

### Install dependencies
```bash
pip install redis flask twilio python-dotenv haversine scikit-learn numpy torch torch-geometric kafka-python neo4j
```

### Configure credentials
Create `.env` in project root (see `.env.example`):
```
TWILIO_SID=your_twilio_sid
TWILIO_TOKEN=your_twilio_token
TWILIO_PHONE=+1xxxxxxxxxx
EMAIL_FROM=yourgmail@gmail.com
EMAIL_PASSWORD=your_16char_app_password
```

### Start services (5 windows)

**Window 1 — Redis:**
```bash
cd E:\Redis
redis-server
```

**Window 2 — Neo4j:**
Open Neo4j Desktop → start FraudShield instance

**Window 3 — Zookeeper:**
```bash
cd E:\kafka
.\bin\windows\zookeeper-server-start.bat .\config\zookeeper.properties
```

**Window 4 — Kafka:**
```bash
cd E:\kafka
.\bin\windows\kafka-server-start.bat .\config\server.properties
```

**Window 5 — FraudShield:**
```bash
cd E:\fraud-detection
set KMP_DUPLICATE_LIB_OK=TRUE
python app.py
```

Open browser: `http://localhost:5000`

### Run via Kafka pipeline
```bash
# Terminal A — start consumer
python kafka_consumer.py

# Terminal B — send test transactions
python kafka_producer.py
```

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
    "last_transaction_location": [27.7172, 85.3240],
    "last_transaction_timestamp": "2026-04-25T02:10:00",
    "hour": 2,
    "device_id": "Windows-Chrome-Unknown",
    "transaction_type": "remittance"
  }'
```

---

## 🛠️ Tech Stack

| Tool | Purpose |
|------|---------|
| Apache Kafka | Async transaction streaming |
| Redis | Velocity counter cache + geo state |
| Neo4j | Live account relationship graph |
| PyTorch Geometric | Graph Convolutional Network (GCN) |
| PyTorch LSTM | Transaction sequence anomaly detection |
| scikit-learn | Isolation Forest per-user model |
| haversine | GPS distance + travel speed |
| Twilio | SMS OTP (Sparrow SMS in production) |
| Gmail SMTP | Email OTP second channel |
| Flask + Chart.js | REST API + live monitoring dashboard |

---

## 🎯 Key Challenges Addressed

| Challenge | Solution |
|-----------|----------|
| False positives | 3-tier BLOCK/OTP/PASS — borderline cases challenged not blocked |
| Context-aware synthesis | Transaction type changes agent weights (remittance vs POS vs QR) |
| Cold-start problem | New users compared to population averages, not blocked outright |
| SIM-swap attacks | Dual-path OTP requires both SMS + Email — SIM-swap only compromises SMS |

---

## 📈 Future Improvements

- Replace LSTM with Transformer for longer sequence memory
- Federated learning across eSewa, Khalti, IME Pay
- Sparrow SMS Nepal-native gateway
- SHAP explainability for regulatory compliance
- MLflow experiment tracking and model versioning
- Docker + Kubernetes for independent agent scaling
- Neo4j cluster for production graph scaling
- Grafana + Prometheus monitoring dashboard

---

## 👨‍💻 Author

**Prabhat Amgain** — Built for the Agentic Fraud Detection Framework Hackathon, Track B: Security & Fraud