import sys
sys.path.append("E:\\fraud-detection")

from agents.velocity_agent import velocity_agent
from agents.geo_agent import geo_agent
from agents.behavior_agent import behavior_agent


def run_pipeline(transaction):
    print(f"\n{'='*60}")
    print(f"TRANSACTION: {transaction['user_id']} | NRs {transaction['amount']} | Hour {transaction['hour']}")
    print(f"Merchant: {transaction['merchant']}")
    print(f"{'='*60}")

    # ── Run all 3 agents ──────────────────────────────────────────────────────
    results = []

    for agent_fn in [velocity_agent, geo_agent, behavior_agent]:
        result = agent_fn(transaction)
        results.append(result)
        print(f"\n[{result['agent'].upper()} AGENT]")
        print(f"  Score  : {result['score']}")
        print(f"  Reason : {result['reason']}")

    # ── Combine scores ────────────────────────────────────────────────────────
    # Weighted average: geo and behavior are stronger signals than velocity
    scores = {r["agent"]: r["score"] for r in results}

    combined_score = (
        scores["velocity"] * 0.25 +
        scores["geo"]      * 0.40 +
        scores["behavior"] * 0.35
    )

    # ── Decision ──────────────────────────────────────────────────────────────
    if combined_score >= 0.75:
        decision = "BLOCK"
        emoji    = "🚫"
    elif combined_score >= 0.28:
        decision = "OTP"
        emoji    = "⚠️"
    else:
        decision = "PASS"
        emoji    = "✅"

    print(f"\n{'─'*60}")
    print(f"COMBINED SCORE : {round(combined_score, 2)}")
    print(f"DECISION       : {emoji}  {decision}")
    print(f"{'─'*60}\n")

    return {
        "decision":       decision,
        "combined_score": round(combined_score, 2),
        "agent_scores":   scores,
    }


# ── Test all 3 scenarios ──────────────────────────────────────────────────────
if __name__ == "__main__":
    from transaction_generator import (
        sita_fraud_scenario,
        sita_normal_scenario,
        borderline_scenario,
    )

    print("\n\n🔴 SCENARIO 1: SITA FRAUD")
    run_pipeline(sita_fraud_scenario())

    print("\n\n🟢 SCENARIO 2: SITA NORMAL")
    run_pipeline(sita_normal_scenario())

    print("\n\n🟡 SCENARIO 3: BORDERLINE")
    run_pipeline(borderline_scenario())