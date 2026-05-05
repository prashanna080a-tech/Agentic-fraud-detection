import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

import torch
import torch.nn as nn
import numpy as np
import json
import sys
sys.path.append("E:\\fraud-detection")

# ── What is LSTM? ──────────────────────────────────────────────────────────────
#
# LSTM = Long Short-Term Memory — a type of neural network designed for SEQUENCES
#
# Normal models look at ONE transaction in isolation:
#   [amount=85000, hour=2, merchant=unknown] → fraud?
#
# LSTM looks at a SEQUENCE of transactions:
#   [800,9AM] → [600,11AM] → [1200,2PM] → [900,10AM] → [85000,2AM]
#   "This last transaction breaks the established pattern" → fraud!
#
# This is how humans think about fraud too — context matters.
# A single NRs 85,000 transaction might be fine for a business owner.
# But for someone who always does NRs 200-1500 grocery payments → anomaly.

# ── LSTM Model ────────────────────────────────────────────────────────────────
class FraudLSTM(nn.Module):
    def __init__(self, input_dim=3, hidden_dim=32, num_layers=2, output_dim=1):
        super(FraudLSTM, self).__init__()

        # LSTM layer — processes the sequence
        # input_dim=3 means each transaction has 3 features:
        # [normalized_amount, normalized_hour, is_known_merchant]
        self.lstm = nn.LSTM(
            input_size=input_dim,
            hidden_size=hidden_dim,
            num_layers=num_layers,
            batch_first=True,    # input shape: [batch, sequence, features]
            dropout=0.2,
        )

        # Final classifier — takes last LSTM output → fraud probability
        self.classifier = nn.Sequential(
            nn.Linear(hidden_dim, 16),
            nn.ReLU(),
            nn.Linear(16, output_dim),
            nn.Sigmoid(),
        )

    def forward(self, x):
        # x shape: [batch, sequence_length, input_dim]
        lstm_out, _  = self.lstm(x)
        # Take only the LAST timestep output — it has seen the full sequence
        last_output  = lstm_out[:, -1, :]
        return self.classifier(last_output)


# ── Generate training data ────────────────────────────────────────────────────
def generate_training_data(num_samples=1000, sequence_length=5):
    """
    Generate synthetic transaction sequences for training.
    Normal sequences: small amounts, daytime, known merchants
    Fraud sequences: large amounts, late night, unknown merchants
    Mixed sequences: normal history then sudden fraud (most realistic)
    """
    X = []  # sequences
    y = []  # labels (0=normal, 1=fraud)

    for _ in range(num_samples):
        label = np.random.choice([0, 1], p=[0.7, 0.3])  # 70% normal, 30% fraud

        if label == 0:
            # Normal sequence — consistent small daytime transactions
            sequence = []
            for _ in range(sequence_length):
                amount   = np.random.uniform(0.001, 0.03)   # NRs 100-3000 normalized
                hour     = np.random.uniform(0.33, 0.75)    # 8AM-6PM normalized
                merchant = 1.0                               # known merchant
                sequence.append([amount, hour, merchant])

        else:
            # Fraud sequence — normal history then sudden anomaly
            sequence = []
            # First 4 transactions look normal
            for _ in range(sequence_length - 1):
                amount   = np.random.uniform(0.001, 0.03)
                hour     = np.random.uniform(0.33, 0.75)
                merchant = 1.0
                sequence.append([amount, hour, merchant])
            # Last transaction is anomalous
            amount   = np.random.uniform(0.5, 1.0)    # NRs 50,000-100,000
            hour     = np.random.uniform(0.0, 0.21)   # midnight-5AM
            merchant = 0.0                             # unknown merchant
            sequence.append([amount, hour, merchant])

        X.append(sequence)
        y.append(label)

    return (
        torch.tensor(X, dtype=torch.float32),
        torch.tensor(y, dtype=torch.float32)
    )


# ── Train LSTM ────────────────────────────────────────────────────────────────
def train_lstm(epochs=200):
    print("Generating training data...")
    X_train, y_train = generate_training_data(num_samples=2000)

    model     = FraudLSTM()
    optimizer = torch.optim.Adam(model.parameters(), lr=0.001)
    criterion = nn.BCELoss()

    print("Training LSTM...")
    model.train()
    for epoch in range(epochs):
        optimizer.zero_grad()
        output = model(X_train).squeeze()
        loss   = criterion(output, y_train)
        loss.backward()
        optimizer.step()

        if (epoch + 1) % 50 == 0:
            # Calculate accuracy
            predictions = (output > 0.5).float()
            accuracy    = (predictions == y_train).float().mean()
            print(f"  Epoch {epoch+1}/{epochs} | Loss: {loss.item():.4f} | Accuracy: {accuracy.item():.2%}")

    print("LSTM training complete!")
    return model


# ── Build transaction sequence from history ───────────────────────────────────
def build_sequence(transaction, user_profile, sequence_length=5):
    """
    Build a sequence of the last N transactions for this user.
    In production this would come from a database.
    For demo: generate synthetic history + current transaction.
    """
    avg_amount = user_profile.get("avg_amount", 2000)
    max_amount = user_profile.get("max_usual_amount", 10000)
    usual_hours = user_profile.get("usual_hours", list(range(9, 19)))
    known_merchants = user_profile.get("known_merchants", [])

    # Generate synthetic normal history for this user
    history = []
    for _ in range(sequence_length - 1):
        hist_amount   = np.random.uniform(avg_amount * 0.5, max_amount) / 100000
        hist_hour     = np.random.choice(usual_hours) / 24
        hist_merchant = 1.0  # assume past transactions were known merchants
        history.append([hist_amount, hist_hour, hist_merchant])

    # Add current transaction as last in sequence
    current_amount   = transaction["amount"] / 100000
    current_hour     = transaction["hour"] / 24
    current_merchant = 1.0 if transaction["merchant"] in known_merchants else 0.0
    history.append([current_amount, current_hour, current_merchant])

    return history


# ── LSTM Agent function ───────────────────────────────────────────────────────
def lstm_agent(transaction, model):
    user_id  = transaction["user_id"]
    amount   = transaction["amount"]
    hour     = transaction["hour"]
    merchant = transaction["merchant"]

    # Load user profile
    profiles_path = "E:\\fraud-detection\\user_profiles.json"
    with open(profiles_path) as f:
        profiles = json.load(f)

    profile = profiles.get(user_id, {
        "avg_amount": 2000,
        "max_usual_amount": 10000,
        "usual_hours": list(range(9, 19)),
        "known_merchants": [],
    })

    # Build sequence
    sequence = build_sequence(transaction, profile)

    # Score with LSTM
    model.eval()
    with torch.no_grad():
        x     = torch.tensor([sequence], dtype=torch.float32)
        score = model(x).item()

    # Build reason
    avg_amount = profile.get("avg_amount", 2000)
    if score > 0.7:
        reason = f"Transaction sequence highly anomalous — NRs {amount} at hour {hour} breaks established pattern"
    elif score > 0.4:
        reason = f"Transaction sequence slightly unusual — NRs {amount} deviates from avg NRs {avg_amount}"
    else:
        reason = f"Transaction sequence normal — consistent with historical pattern"

    return {
        "agent":  "lstm",
        "score":  round(score, 2),
        "reason": reason,
    }


# ── Load or train model ───────────────────────────────────────────────────────
LSTM_MODEL_PATH = "E:\\fraud-detection\\lstm_model.pt"

def get_lstm_model():
    model = FraudLSTM()
    if os.path.exists(LSTM_MODEL_PATH):
        model.load_state_dict(torch.load(LSTM_MODEL_PATH, weights_only=True))
        print("LSTM model loaded from disk")
    else:
        model = train_lstm(epochs=200)
        torch.save(model.state_dict(), LSTM_MODEL_PATH)
        print(f"LSTM model saved to {LSTM_MODEL_PATH}")
    return model


# ── Quick test ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    from transaction_generator import (
        sita_fraud_scenario,
        sita_normal_scenario,
        borderline_scenario,
        you_pokhara_to_gorkha,
    )

    print("Loading/training LSTM model...")
    model = get_lstm_model()

    scenarios = [
        ("SITA FRAUD",       sita_fraud_scenario()),
        ("SITA NORMAL",      sita_normal_scenario()),
        ("BORDERLINE",       borderline_scenario()),
        ("POKHARA → GORKHA", you_pokhara_to_gorkha()),
    ]

    print("\n" + "="*50)
    for name, txn in scenarios:
        result = lstm_agent(txn, model)
        print(f"\n[{name}]")
        for k, v in result.items():
            print(f"  {k}: {v}")