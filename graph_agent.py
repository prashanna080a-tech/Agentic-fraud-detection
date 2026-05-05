cat .gitignoreimport os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.nn import GCNConv
from torch_geometric.data import Data
import sys
sys.path.append("E:\\fraud-detection")
from graph_data import build_graph, ACCOUNTS


# ── GNN Architecture ──────────────────────────────────────────────────────────
class FraudGNN(nn.Module):
    def __init__(self, input_dim, hidden_dim, output_dim):
        super(FraudGNN, self).__init__()
        self.conv1     = GCNConv(input_dim, hidden_dim)
        self.conv2     = GCNConv(hidden_dim, hidden_dim)
        self.classifier = nn.Linear(hidden_dim, output_dim)
        self.dropout   = nn.Dropout(p=0.3)

    def forward(self, x, edge_index):
        x = self.conv1(x, edge_index)
        x = F.relu(x)
        x = self.dropout(x)
        x = self.conv2(x, edge_index)
        x = F.relu(x)
        x = self.classifier(x)
        return torch.sigmoid(x)


# ── Train ─────────────────────────────────────────────────────────────────────
def train_gnn(graph, epochs=500):
    model     = FraudGNN(input_dim=4, hidden_dim=32, output_dim=1)
    optimizer = torch.optim.Adam(model.parameters(), lr=0.05)
    criterion = nn.BCELoss()

    model.train()
    for epoch in range(epochs):
        optimizer.zero_grad()
        out  = model(graph.x, graph.edge_index).squeeze()
        loss = criterion(out, graph.y)
        loss.backward()
        optimizer.step()

        if (epoch + 1) % 100 == 0:
            print(f"  Epoch {epoch+1}/{epochs} | Loss: {loss.item():.4f}")

    print("GNN training complete!")
    return model


# ── Count fraud connections for a node ───────────────────────────────────────
def count_fraud_connections(user_idx, graph):
    """Count how many known fraud accounts this node is directly connected to"""
    fraud_names = []
    edges = graph.edge_index.t().tolist()
    for src, dst in edges:
        if src == user_idx and ACCOUNTS.get(dst, [None]*6)[5] == 1:
            fraud_names.append(ACCOUNTS[dst][0])
    return fraud_names


# ── Main graph agent ──────────────────────────────────────────────────────────
def graph_agent(transaction, model, graph):
    user_id   = transaction["user_id"]
    device_id = transaction.get("device_id", "unknown")
    amount    = transaction["amount"]
    hour      = transaction["hour"]

    # Find user in graph
    user_idx = None
    for idx, (name, *_) in ACCOUNTS.items():
        if name == user_id:
            user_idx = idx
            break

    if user_idx is not None:
        # ── Get GNN score ─────────────────────────────────────────────────────
        model.eval()
        with torch.no_grad():
            scores    = model(graph.x, graph.edge_index).squeeze()
            gnn_score = scores[user_idx].item()

        # ── Count direct fraud connections ────────────────────────────────────
        fraud_connections = count_fraud_connections(user_idx, graph)
        num_fraud         = len(fraud_connections)

        # ── Connection penalty ────────────────────────────────────────────────
        # GNN alone may score low if user's OWN features look normal
        # But if they're CONNECTED to fraud accounts → that's a strong signal
        # We add a direct penalty based on number of fraud connections
        if num_fraud >= 2:
            connection_penalty = 0.6
            conn_reason = f"Directly connected to {num_fraud} fraud accounts: {fraud_connections}"
        elif num_fraud == 1:
            connection_penalty = 0.35
            conn_reason = f"Directly connected to 1 fraud account: {fraud_connections}"
        else:
            connection_penalty = 0.0
            conn_reason = "No direct connections to known fraud accounts"

        # ── Final score = GNN score + connection penalty (capped at 1.0) ──────
        final_score = min(1.0, gnn_score + connection_penalty)

        return {
            "agent":             "graph",
            "score":             round(final_score, 2),
            "reason":            conn_reason,
            "gnn_score":         round(gnn_score, 2),
            "fraud_connections": num_fraud,
        }

    else:
        # ── Unknown user ──────────────────────────────────────────────────────
        # Check if their device matches any known fraud account device
        suspicious_devices = ["Windows-Chrome-Unknown"]
        if device_id in suspicious_devices:
            score  = 0.75
            reason = f"Device '{device_id}' linked to known fraud accounts"
        else:
            score  = 0.2
            reason = f"New user with no graph history"

        return {
            "agent":             "graph",
            "score":             score,
            "reason":            reason,
            "gnn_score":         0.0,
            "fraud_connections": 0,
        }


# ── Load or train model ───────────────────────────────────────────────────────
MODEL_PATH = "E:\\fraud-detection\\gnn_model.pt"

def get_model(graph):
    model = FraudGNN(input_dim=4, hidden_dim=32, output_dim=1)
    if os.path.exists(MODEL_PATH):
        model.load_state_dict(torch.load(MODEL_PATH, weights_only=True))
        print("GNN model loaded from disk")
    else:
        print("Training GNN model...")
        model = train_gnn(graph, epochs=500)
        torch.save(model.state_dict(), MODEL_PATH)
        print(f"GNN model saved to {MODEL_PATH}")
    return model


# ── Quick test ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    from transaction_generator import (
        sita_fraud_scenario,
        sita_normal_scenario,
        borderline_scenario,
        you_pokhara_to_gorkha,
    )

    print("Building graph...")
    graph = build_graph()

    print("\nTraining/loading GNN...")
    model = get_model(graph)

    scenarios = [
        ("SITA FRAUD",       sita_fraud_scenario()),
        ("SITA NORMAL",      sita_normal_scenario()),
        ("BORDERLINE",       borderline_scenario()),
        ("POKHARA → GORKHA", you_pokhara_to_gorkha()),
    ]

    print("\n" + "="*50)
    for name, txn in scenarios:
        result = graph_agent(txn, model, graph)
        print(f"\n[{name}]")
        for k, v in result.items():
            print(f"  {k}: {v}")