import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

import sys
import json
import redis
sys.path.append("E:\\fraud-detection")

from kafka import KafkaConsumer

# ── What is Kafka Consumer? ───────────────────────────────────────────────────
# A consumer READS messages from a Kafka topic.
# Think of it like a news subscriber — it listens to the transactions channel.
# As soon as a transaction arrives → consumer processes it immediately.
#
# Key advantage over direct API calls:
# - If our fraud system goes down momentarily → Kafka buffers transactions
# - When system comes back up → processes all buffered transactions
# - No transaction is ever lost
# - Multiple consumers can process in parallel for high throughput

r = redis.Redis(host='localhost', port=6379, decode_responses=True)

def get_consumer():
    return KafkaConsumer(
        "transactions",                           # topic to listen to
        bootstrap_servers=['localhost:9092'],
        value_deserializer=lambda v: json.loads(v.decode('utf-8')),
        auto_offset_reset='earliest',             # read from beginning if new consumer
        group_id='fraud-detection-group',         # consumer group ID
        consumer_timeout_ms=10000,                # stop after 10s of no messages
    )


def process_transaction(transaction):
    """Process one transaction through the full orchestrator pipeline"""
    # Convert lists back to tuples for haversine
    transaction["device_location"]  = tuple(transaction["device_location"])
    transaction["account_location"] = tuple(transaction["account_location"])
    if transaction.get("last_transaction_location"):
        transaction["last_transaction_location"] = tuple(transaction["last_transaction_location"])

    from orchestrator import orchestrate
    return orchestrate(transaction)


if __name__ == "__main__":
    print("="*65)
    print("FraudShield Kafka Consumer started")
    print("Listening to topic: 'transactions'")
    print("Waiting for transactions...")
    print("="*65)

    # Flush Redis for clean test
    r.flushall()

    try:
        consumer = get_consumer()
        results  = []

        for message in consumer:
            transaction = message.value
            print(f"\n[KAFKA] Received transaction from partition {message.partition}, offset {message.offset}")

            result = process_transaction(transaction)
            results.append(result)

            # Flush Redis between scenarios for clean test
            r.flushall()

        print("\n" + "="*65)
        print("SUMMARY OF ALL DECISIONS:")
        print("="*65)
        for i, result in enumerate(results, 1):
            decision = result["decision"]
            score    = result["combined_score"]
            emoji    = "🚫" if decision == "BLOCK" else "⚠️" if decision == "OTP" else "✅"
            print(f"  Transaction {i}: {emoji} {decision} (score: {score})")

    except Exception as e:
        print(f"Kafka connection failed: {e}")
        print("Make sure Kafka is running on localhost:9092")