"""
Fraud detector agent — pure functions, no state ownership.

Runs five risk checks against transaction history and returns
a scored fraud assessment with a recommendation.
"""
import math
from datetime import datetime, timedelta
from models.agents import MerchantReputation


HIGH_RISK_MCCS = {"7995", "5094", "5944", "7801", "7802"}
_DEFAULT_BASELINE = 100.0
_PROFILE_THRESHOLDS = {"conservative": 40, "balanced": 60, "aggressive": 80}


def build_consumer_baseline(payment_token: str, state) -> dict:
    """
    Compute a behavioral baseline from all settled and authorized
    transactions for this token.  Returns zeros/empty lists when
    fewer than one transaction exists.
    """
    relevant = [
        t for t in state.transactions.values()
        if t.payment_token == payment_token and t.status in ("settled", "authorized")
    ]

    if not relevant:
        return {
            "average_amount": 0.0,
            "std_dev_amount": 0.0,
            "typical_mccs": [],
            "typical_merchants": [],
            "avg_transactions_per_day": 0.0,
            "transaction_count": 0,
        }

    amounts = [t.amount for t in relevant]
    count = len(amounts)
    avg = sum(amounts) / count
    variance = sum((a - avg) ** 2 for a in amounts) / count
    std_dev = math.sqrt(variance)

    typical_mccs = list({t.mcc for t in relevant if t.mcc})
    typical_merchants = list({t.merchant_id for t in relevant})

    if count >= 2:
        timestamps = [
            datetime.fromisoformat(t.created_at.rstrip("Z")) for t in relevant
        ]
        earliest = min(timestamps)
        latest = max(timestamps)
        # Clamp to at least 1 day so we never divide by near-zero
        days_span = max((latest - earliest).total_seconds() / 86400, 1.0)
        avg_per_day = round(count / days_span, 2)
    else:
        avg_per_day = float(count)

    return {
        "average_amount": round(avg, 2),
        "std_dev_amount": round(std_dev, 2),
        "typical_mccs": typical_mccs,
        "typical_merchants": typical_merchants,
        "avg_transactions_per_day": avg_per_day,
        "transaction_count": count,
    }


def get_merchant_reputation_score(merchant_id: str, state) -> MerchantReputation:
    rep = state.merchant_reputations.get(merchant_id)
    if rep is None:
        return MerchantReputation(merchant_id=merchant_id, reputation_score=50, risk_category="standard")
    return rep


def update_merchant_reputation(
    merchant_id: str, was_fraud: bool, was_chargeback: bool, state
) -> MerchantReputation:
    rep = state.merchant_reputations.get(merchant_id)
    if rep is None:
        rep = MerchantReputation(merchant_id=merchant_id)
        state.merchant_reputations[merchant_id] = rep
    rep.total_transactions += 1
    if was_fraud:
        rep.total_fraud_transactions += 1
    if was_chargeback:
        rep.total_chargebacks += 1
    total = rep.total_transactions
    rep.fraud_rate = round(rep.total_fraud_transactions / total, 4) if total > 0 else 0.0
    rep.chargeback_rate = round(rep.total_chargebacks / total, 4) if total > 0 else 0.0
    rep.reputation_score = max(0, 100 - rep.total_fraud_transactions * 2 - rep.total_chargebacks * 3)
    if rep.reputation_score >= 80:
        rep.risk_category = "trusted"
    elif rep.reputation_score >= 60:
        rep.risk_category = "standard"
    elif rep.reputation_score >= 40:
        rep.risk_category = "elevated"
    else:
        rep.risk_category = "high_risk"
    rep.last_updated = datetime.utcnow().isoformat() + "Z"
    return rep


def get_risk_threshold(state) -> int:
    if getattr(state, "threshold_manually_overridden", False):
        return getattr(state, "risk_threshold", 60)
    profile = getattr(state, "active_issuer_profile", "balanced")
    return _PROFILE_THRESHOLDS.get(profile, 60)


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

    # ── Check 5: Behavioral deviation (25 + 10 pts) ───────────────────────────
    # Skipped when there are fewer than 3 historical transactions for this token.
    baseline = build_consumer_baseline(payment_token, state)
    if baseline["transaction_count"] >= 3:
        if amount > baseline["average_amount"] + 2 * baseline["std_dev_amount"]:
            risk_score += 25
            signals.append("behavioral_deviation")
        if merchant and merchant.mcc not in baseline["typical_mccs"]:
            risk_score += 10
            signals.append("mcc_deviation")

    # ── Check 6: Merchant reputation (up to ±30 pts) ─────────────────────────
    rep = get_merchant_reputation_score(merchant_id, state)
    if rep.risk_category == "high_risk":
        risk_score += 30
        signals.append("merchant_high_risk")
    elif rep.risk_category == "elevated":
        risk_score += 15
        signals.append("merchant_elevated_risk")
    elif rep.risk_category == "trusted":
        risk_score -= 10
        signals.append("merchant_trusted")

    risk_score = max(0, min(risk_score, 100))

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
