import os
import json
import sys
sys.path.append("E:\\fraud-detection")

from kafka import KafkaProducer
from transaction_generator import (
    sita_fraud_scenario,
    sita_normal_scenario,
    borderline_scenario,
    you_pokhara_to_gorkha,
)

# ── What is Kafka Producer? ───────────────────────────────────────────────────
# A producer SENDS messages to a Kafka topic.
# Think of it like a news publisher — it publishes transactions to a channel.
# Multiple consumers (agents) can read from the same channel simultaneously.
#
# In production: eSewa payment gateway would be the producer.
# Every time a user makes a payment → producer sends it to Kafka.

def get_producer():
    return KafkaProducer(
        bootstrap_servers=['localhost:9092'],
        value_serializer=lambda v: json.dumps(v).encode('utf-8'),
    )

def send_transaction(producer, transaction, transaction_type="default"):
    """Send a transaction to the 'transactions' Kafka topic"""
    transaction["transaction_type"] = transaction_type

    # Convert tuples to lists for JSON serialization
    transaction["device_location"]  = list(transaction["device_location"])
    transaction["account_location"] = list(transaction["account_location"])
    if transaction.get("last_transaction_location"):
        transaction["last_transaction_location"] = list(transaction["last_transaction_location"])

    producer.send("transactions", value=transaction)
    producer.flush()
    print(f"  [PRODUCER] Sent: {transaction['user_id']} | NRs {transaction['amount']} | {transaction_type}")


if __name__ == "__main__":
    print("Connecting to Kafka...")
    try:
        producer = get_producer()
        print("Connected! Sending test transactions...\n")

        scenarios = [
            (sita_fraud_scenario(),     "remittance", "🔴 FRAUD"),
            (sita_normal_scenario(),    "POS",        "🟢 NORMAL"),
            (borderline_scenario(),     "QR",         "🟡 BORDERLINE"),
            (you_pokhara_to_gorkha(),   "POS",        "🟢 TRAVEL"),
        ]

        for txn, txn_type, label in scenarios:
            print(f"{label}")
            send_transaction(producer, txn, txn_type)

        print("\nAll transactions sent to Kafka topic 'transactions'!")
        print("Run kafka_consumer.py to process them.")

    except Exception as e:
        print(f"Kafka connection failed: {e}")
        print("Make sure Kafka is running on localhost:9092")