import sys
import time
sys.path.append("E:\\fraud-detection")

from flask import Flask, request, jsonify, render_template_string
from orchestrator import orchestrate
from transaction_generator import sita_fraud_scenario, sita_normal_scenario, borderline_scenario

app = Flask(__name__)

# Store recent transactions for dashboard
recent_transactions = []

# ── HTML Dashboard ────────────────────────────────────────────────────────────
DASHBOARD_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>FraudShield — Live Dashboard</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: Arial, sans-serif; background: #0f0f0f; color: #eee; padding: 20px; }
        h1 { color: #fff; margin-bottom: 5px; }
        .subtitle { color: #888; font-size: 13px; margin-bottom: 25px; }
        .stats { display: flex; gap: 15px; margin-bottom: 25px; }
        .stat { background: #1a1a1a; border-radius: 8px; padding: 15px 20px; flex: 1; text-align: center; }
        .stat-num { font-size: 28px; font-weight: bold; }
        .stat-label { font-size: 12px; color: #888; margin-top: 4px; }
        .block-color { color: #ff4444; }
        .otp-color { color: #ffaa00; }
        .pass-color { color: #44ff88; }
        table { width: 100%; border-collapse: collapse; background: #1a1a1a; border-radius: 8px; overflow: hidden; }
        th { background: #222; padding: 12px 15px; text-align: left; font-size: 12px; color: #888; text-transform: uppercase; }
        td { padding: 12px 15px; border-bottom: 1px solid #222; font-size: 13px; }
        tr:last-child td { border-bottom: none; }
        .badge { padding: 3px 10px; border-radius: 20px; font-size: 12px; font-weight: bold; }
        .badge-block { background: #3a0000; color: #ff4444; }
        .badge-otp   { background: #2a1f00; color: #ffaa00; }
        .badge-pass  { background: #003a15; color: #44ff88; }
        .test-btns { display: flex; gap: 10px; margin-bottom: 20px; }
        .btn { padding: 10px 20px; border: none; border-radius: 6px; cursor: pointer; font-size: 13px; font-weight: bold; }
        .btn-fraud { background: #ff4444; color: #fff; }
        .btn-normal { background: #44ff88; color: #000; }
        .btn-border { background: #ffaa00; color: #000; }
        .btn:hover { opacity: 0.85; }
        .latency { color: #888; font-size: 12px; }
        .score { font-family: monospace; }
    </style>
</head>
<body>
    <h1>🛡️ FraudShield — Live Dashboard</h1>
    <p class="subtitle">Agentic Fraud Detection Framework — Real-time transaction monitoring</p>

    <div class="stats">
        <div class="stat">
            <div class="stat-num">{{ total }}</div>
            <div class="stat-label">Total Transactions</div>
        </div>
        <div class="stat">
            <div class="stat-num block-color">{{ blocked }}</div>
            <div class="stat-label">Blocked</div>
        </div>
        <div class="stat">
            <div class="stat-num otp-color">{{ otp }}</div>
            <div class="stat-label">OTP Challenged</div>
        </div>
        <div class="stat">
            <div class="stat-num pass-color">{{ passed }}</div>
            <div class="stat-label">Passed</div>
        </div>
    </div>

    <div class="test-btns">
        <button class="btn btn-fraud"  onclick="test('fraud')">🔴 Test Fraud Transaction</button>
        <button class="btn btn-normal" onclick="test('normal')">🟢 Test Normal Transaction</button>
        <button class="btn btn-border" onclick="test('borderline')">🟡 Test Borderline Transaction</button>
    </div>

    <table>
        <thead>
            <tr>
                <th>User</th>
                <th>Amount (NRs)</th>
                <th>Merchant</th>
                <th>Type</th>
                <th>Score</th>
                <th>Decision</th>
                <th>Latency</th>
            </tr>
        </thead>
        <tbody>
            {% for txn in transactions %}
            <tr>
                <td>{{ txn.user_id }}</td>
                <td>{{ txn.amount }}</td>
                <td>{{ txn.merchant }}</td>
                <td>{{ txn.transaction_type }}</td>
                <td class="score">{{ txn.score }}</td>
                <td>
                    {% if txn.decision == 'BLOCK' %}
                        <span class="badge badge-block">🚫 BLOCK</span>
                    {% elif txn.decision == 'OTP' %}
                        <span class="badge badge-otp">⚠️ OTP</span>
                    {% else %}
                        <span class="badge badge-pass">✅ PASS</span>
                    {% endif %}
                </td>
                <td class="latency">{{ txn.latency_ms }}ms</td>
            </tr>
            {% endfor %}
            {% if not transactions %}
            <tr><td colspan="7" style="text-align:center; color:#555; padding:30px;">No transactions yet — click a test button above</td></tr>
            {% endif %}
        </tbody>
    </table>

    <script>
        async function test(type) {
            const res = await fetch('/test/' + type);
            const data = await res.json();
            location.reload();
        }
    </script>
</body>
</html>
"""

# ── Routes ────────────────────────────────────────────────────────────────────

@app.route('/')
def dashboard():
    blocked = sum(1 for t in recent_transactions if t['decision'] == 'BLOCK')
    otp     = sum(1 for t in recent_transactions if t['decision'] == 'OTP')
    passed  = sum(1 for t in recent_transactions if t['decision'] == 'PASS')
    return render_template_string(
        DASHBOARD_HTML,
        transactions=list(reversed(recent_transactions)),
        total=len(recent_transactions),
        blocked=blocked,
        otp=otp,
        passed=passed,
    )


@app.route('/transaction', methods=['POST'])
def process_transaction():
    """
    Main API endpoint. Send a transaction JSON and get a fraud decision back.
    Example:
    POST /transaction
    {
        "user_id": "sita_001",
        "amount": 85000,
        "merchant": "unfamiliar_merchant_xyz",
        "device_location": [26.8065, 87.2846],
        "account_location": [27.7172, 85.3240],
        "hour": 2,
        "transaction_type": "remittance"
    }
    """
    data = request.get_json()
    if not data:
        return jsonify({"error": "No transaction data provided"}), 400

    # Convert lists to tuples for haversine
    data['device_location']  = tuple(data['device_location'])
    data['account_location'] = tuple(data['account_location'])

    result = orchestrate(data)

    # Store for dashboard
    recent_transactions.append({
        "user_id":          data.get("user_id"),
        "amount":           data.get("amount"),
        "merchant":         data.get("merchant"),
        "transaction_type": data.get("transaction_type", "default"),
        "score":            result["combined_score"],
        "decision":         result["decision"],
        "latency_ms":       result["latency_ms"],
    })

    return jsonify(result)


@app.route('/test/<scenario>')
def test_scenario(scenario):
    """Quick test endpoints for the dashboard buttons"""
    scenarios = {
        "fraud":      sita_fraud_scenario,
        "normal":     sita_normal_scenario,
        "borderline": borderline_scenario,
    }

    if scenario not in scenarios:
        return jsonify({"error": "Unknown scenario"}), 400

    txn = scenarios[scenario]()
    txn["transaction_type"] = {
        "fraud":      "remittance",
        "normal":     "POS",
        "borderline": "QR",
    }[scenario]

    # Convert tuples for JSON
    txn["device_location"]  = list(txn["device_location"])
    txn["account_location"] = list(txn["account_location"])

    result = orchestrate(txn)

    recent_transactions.append({
        "user_id":          txn.get("user_id"),
        "amount":           txn.get("amount"),
        "merchant":         txn.get("merchant"),
        "transaction_type": txn.get("transaction_type"),
        "score":            result["combined_score"],
        "decision":         result["decision"],
        "latency_ms":       result["latency_ms"],
    })

    return jsonify(result)


# ── Run ───────────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    print("\n🛡️  FraudShield API starting...")
    print("   Dashboard : http://localhost:5000")
    print("   API       : POST http://localhost:5000/transaction\n")
    app.run(debug=True, port=5000)