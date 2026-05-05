import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

import torch
import numpy as np
from torch_geometric.data import Data

# ── What is a Graph? ──────────────────────────────────────────────────────────
# A graph has NODES and EDGES
# NODES = accounts (each account is a node)
# EDGES = connections between accounts (shared device, shared merchant)
#
# Example:
#   sita_001 ──shares device──► unknown_account_3 (known fraud)
#   sita_001 ──same merchant──► unknown_account_5 (known fraud)
#   → sita_001 is connected to fraud ring

# ── Account nodes ─────────────────────────────────────────────────────────────
# Each account has features: [avg_amount, usual_hour, num_known_merchants, is_new_device]
# These are the INPUT features to the GNN

ACCOUNTS = {
    # index: (name,              avg_amt, usual_hour, num_merchants, is_new_device, is_fraud)
    0: ("sita_001",              850,     13,          4,             1,             0),  # our user
    1: ("ram_002",               2000,    15,          3,             0,             0),  # borderline
    2: ("fraud_account_1",       95000,   2,           1,             1,             1),  # known fraud
    3: ("fraud_account_2",       87000,   3,           1,             1,             1),  # known fraud
    4: ("fraud_account_3",       78000,   1,           1,             1,             1),  # known fraud
    5: ("normal_account_1",      1200,    12,          5,             0,             0),  # normal
    6: ("normal_account_2",      950,     14,          4,             0,             0),  # normal
    7: ("normal_account_3",      1800,    11,          6,             0,             0),  # normal
    8: ("suspicious_account_1",  45000,   2,           1,             1,             1),  # fraud
    9: ("suspicious_account_2",  55000,   3,           1,             1,             1),  # fraud
}

# ── Edge connections ───────────────────────────────────────────────────────────
# (account_a, account_b) means they share a device or merchant
# This is how we detect fraud rings

EDGES = [
    # sita_001 shares device with known fraud accounts (suspicious!)
    (0, 2),  # sita ↔ fraud_account_1 (same device: Windows-Chrome-Unknown)
    (0, 3),  # sita ↔ fraud_account_2 (same merchant: unfamiliar_merchant_xyz)

    # fraud ring connections
    (2, 3),  # fraud accounts connected to each other
    (2, 8),
    (3, 9),
    (8, 9),
    (8, 4),
    (9, 4),

    # normal accounts connected to each other (safe cluster)
    (1, 5),
    (5, 6),
    (6, 7),
    (1, 7),
]


def build_graph():
    """
    Converts our account data into a PyTorch Geometric graph object.
    This is the format the GNN expects as input.
    """

    # ── Node features matrix ──────────────────────────────────────────────────
    # Shape: [num_accounts, num_features]
    # Each row = one account's features
    # Normalize all values to 0-1 range for better training

    node_features = []
    labels        = []

    for idx, (name, avg_amt, usual_hour, num_merchants, is_new_device, is_fraud) in ACCOUNTS.items():
        features = [
            avg_amt / 100000,        # normalize amount (max ~100k)
            usual_hour / 24,         # normalize hour (max 24)
            num_merchants / 10,      # normalize merchant count
            float(is_new_device),    # already 0 or 1
        ]
        node_features.append(features)
        labels.append(is_fraud)

    x = torch.tensor(node_features, dtype=torch.float)
    y = torch.tensor(labels, dtype=torch.float)

    # ── Edge index matrix ─────────────────────────────────────────────────────
    # Shape: [2, num_edges]
    # Row 0 = source nodes, Row 1 = destination nodes
    # PyG expects edges in BOTH directions (undirected graph)

    edge_list = EDGES + [(b, a) for a, b in EDGES]  # add reverse edges
    edge_index = torch.tensor(edge_list, dtype=torch.long).t().contiguous()

    # ── Create PyG Data object ────────────────────────────────────────────────
    graph = Data(x=x, edge_index=edge_index, y=y)

    print(f"Graph built:")
    print(f"  Nodes (accounts) : {graph.num_nodes}")
    print(f"  Edges (connections): {graph.num_edges}")
    print(f"  Node features    : {graph.num_node_features}")
    print(f"  Fraud accounts   : {int(y.sum().item())}")

    return graph


if __name__ == "__main__":
    graph = build_graph()
    print("\nNode features (first 3 accounts):")
    for i in range(3):
        name = ACCOUNTS[i][0]
        print(f"  {name}: {graph.x[i].tolist()}")
    print("\nEdge connections:")
    edges = graph.edge_index.t().tolist()
    for src, dst in edges[:len(EDGES)]:
        print(f"  {ACCOUNTS[src][0]} ↔ {ACCOUNTS[dst][0]}")