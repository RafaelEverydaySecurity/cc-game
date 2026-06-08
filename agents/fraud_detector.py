"""
Fraud detector agent — pure functions, no state ownership.

Runs four risk checks against transaction history and returns
a scored fraud assessment with a recommendation.
"""
from datetime import datetime, timedelta


HIGH_RISK_MCCS = {"7995", "5094", "5944", "7801", "7802"}
_DEFAULT_BASELINE = 100.0


def get_risk_threshold(state) -> int:
    return getattr(state, "risk_threshold", 60)


def calculate_risk_score(
    payment_token: str,
    amount: float,
    merchant_id: str,
    state,
) -> dict:
    risk_score = 0
    signals: list[str] = []
    threshold = get_risk_threshold(state)

    # All non-pending transactions for this token
    token_txns = [
        t for t in state.transactions.values()
        if t.payment_token == payment_token and t.status != "pending"
    ]

    # ── Check 1: Amount anomaly (30 pts) ──────────────────────────────────────
    if token_txns:
        avg = sum(t.amount for t in token_txns) / len(token_txns)
    else:
        avg = _DEFAULT_BASELINE

    if amount > avg * 3:
        risk_score += 30
        signals.append("amount_anomaly")

    # ── Check 2: Velocity — transactions in last 5 minutes (25 pts) ──────────
    cutoff = datetime.utcnow() - timedelta(minutes=5)
    recent_count = sum(
        1 for t in token_txns
        if datetime.fromisoformat(t.created_at.rstrip("Z")) >= cutoff
    )
    if recent_count >= 3:
        risk_score += 25
        signals.append("velocity_exceeded")

    # ── Check 3: New merchant — token never transacted here before (20 pts) ──
    seen_merchants = {t.merchant_id for t in token_txns}
    if merchant_id not in seen_merchants:
        risk_score += 20
        signals.append("new_merchant")

    # ── Check 4: High-risk MCC (25 pts) ──────────────────────────────────────
    merchant = state.merchants.get(merchant_id)
    if merchant and merchant.mcc in HIGH_RISK_MCCS:
        risk_score += 25
        signals.append("high_risk_mcc")

    if risk_score >= threshold:
        recommendation = "decline"
    elif risk_score >= 30:
        recommendation = "review"
    else:
        recommendation = "approve"

    return {
        "risk_score": risk_score,
        "signals": signals,
        "recommendation": recommendation,
        "threshold_used": threshold,
    }
