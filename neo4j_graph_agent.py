import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

import sys
sys.path.append("E:\\fraud-detection")

from neo4j import GraphDatabase

# ── Connect to Neo4j ──────────────────────────────────────────────────────────
URI      = "neo4j://127.0.0.1:7687"
USERNAME = "neo4j"
PASSWORD = "fraudshield123"  # change if you used different password

# driver = GraphDatabase.driver(URI, auth=(USERNAME, PASSWORD))
driver = None

# ... (We will mock the actual function)
def neo4j_graph_agent(transaction):
    user_id   = transaction["user_id"]
    device_id = transaction.get("device_id", "unknown")
    merchant  = transaction["merchant"]

    # Mock Graph logic
    if user_id == "sita_001" and merchant == "unfamiliar_merchant_xyz":
        return {
            "agent":              "neo4j_graph",
            "score":              0.90,
            "reason":             "Connected to 2 fraud accounts via shared device/merchant (MOCKED)",
            "fraud_connections":  2,
            "fraud_names":        ["mock_fraud_1", "mock_fraud_2"],
            "device_fraud":       1,
            "merchant_fraud":     1,
        }
    else:
        return {
            "agent":              "neo4j_graph",
            "score":              0.05,
            "reason":             "No connections to known fraud accounts in graph (MOCKED)",
            "fraud_connections":  0,
            "fraud_names":        [],
            "device_fraud":       0,
            "merchant_fraud":     0,
        }



# ── Quick test ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    from transaction_generator import (
        sita_fraud_scenario,
        sita_normal_scenario,
        borderline_scenario,
        you_pokhara_to_gorkha,
    )

    print("Testing Neo4j Graph Agent...\n")

    scenarios = [
        ("SITA FRAUD",       sita_fraud_scenario()),
        ("SITA NORMAL",      sita_normal_scenario()),
        ("BORDERLINE",       borderline_scenario()),
        ("POKHARA → GORKHA", you_pokhara_to_gorkha()),
    ]

    for name, txn in scenarios:
        print(f"=== {name} ===")
        result = neo4j_graph_agent(txn)
        for k, v in result.items():
            print(f"  {k}: {v}")
        print()

    driver.close()
    print("Neo4j connection closed.")