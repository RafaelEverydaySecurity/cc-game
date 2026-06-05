"""
Network agent — pure functions, no state ownership.

Responsibilities:
- Route authorization requests to the correct issuer via BIN lookup
- Calculate interchange fees (paid by acquirer to issuer)
- Calculate network assessment fees (paid to the network)
- Log transactions to the network ledger
- (Phase 3b+) Multilateral netting and STIP processing
"""
from datetime import datetime


def route_to_issuer(payment_token: str, state) -> str | None:
    """
    Returns the issuer_id responsible for a payment token's BIN,
    or None if the BIN is not in the routing table.
    """
    if state.network is None:
        return None
    bin_prefix = payment_token[:6]
    return state.network.routing_table.get(bin_prefix)


def calculate_interchange(mcc: str, amount: float, state) -> float:
    """
    Returns the interchange fee (in USD) for a given MCC and amount.
    Falls back to the "default" rate if the MCC is not in interchange_rules.
    Applies a 0.1% premium for transactions over $200.
    """
    if state.network is None:
        return 0.0
    rules = state.network.interchange_rules
    rate = rules.get(mcc, rules.get("default", 0.020))
    if amount > 200.0:
        rate += 0.001  # 0.1% premium for large transactions
    return round(amount * rate, 4)


def interchange_premium_applies(amount: float) -> bool:
    """Returns True if the large-transaction interchange premium applies."""
    return amount > 200.0


def calculate_assessment(amount: float, state) -> float:
    """Returns the network assessment fee (in USD) for a given transaction amount."""
    if state.network is None:
        return 0.0
    fee = state.network.assessment_fee
    return round(amount * fee.rate_pct + fee.fixed_fee, 4)


def log_transaction(transaction_id: str, state) -> None:
    """Appends transaction_id to the network transaction_ledger and updates audit trail."""
    if state.network is not None:
        state.network.transaction_ledger.append(transaction_id)
    txn = state.transactions.get(transaction_id)
    if txn:
        txn.audit_trail.append({
            "agent": "network",
            "action": "transaction_logged",
            "timestamp": datetime.utcnow().isoformat() + "Z",
        })


def update_congestion(state) -> dict:
    """
    Increments network congestion by 10 per authorization call.
    Updates status: healthy (<80), degraded (>=80), critical (>=100).
    Returns penalty_points: 0 (healthy), -2 (degraded), -5 (critical).
    """
    nh = state.network_health
    nh["congestion_level"] = nh.get("congestion_level", 0) + 10
    level = nh["congestion_level"]
    if level >= 100:
        nh["status"] = "critical"
        penalty = -5
    elif level >= 80:
        nh["status"] = "degraded"
        penalty = -2
    else:
        nh["status"] = "healthy"
        penalty = 0
    return {"congestion_level": level, "status": nh["status"], "penalty_points": penalty}


def reset_congestion(state) -> None:
    """Resets network congestion to zero on settlement completion."""
    state.network_health["congestion_level"] = 0
    state.network_health["status"] = "healthy"


def compute_net_settlement_positions(state) -> dict:
    """
    Aggregates all cleared transactions and returns each participant's
    net position. Implemented in Phase 3b.
    """
    ...
