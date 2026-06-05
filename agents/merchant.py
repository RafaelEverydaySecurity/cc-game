"""
Merchant agent — pure functions, no state ownership.

Responsibilities:
- Validate that a MID is known and registered with the acquirer
- Track authorized transactions per merchant
- MCC risk classification and chargeback threshold enforcement
- Batch summary tracking across the full lifecycle
"""
from datetime import datetime


HIGH_RISK_MCCS = {"5094", "7995", "5912", "5944"}
LOW_RISK_MCCS = {"5411", "4111", "5541"}

CHARGEBACK_THRESHOLDS = {
    "high": 0.005,    # 0.5%
    "low": 0.015,     # 1.5%
    "standard": 0.010, # 1.0%
}


def get_mcc_risk(mcc: str) -> str:
    """Returns 'high', 'low', or 'standard' risk classification for a given MCC."""
    if mcc in HIGH_RISK_MCCS:
        return "high"
    if mcc in LOW_RISK_MCCS:
        return "low"
    return "standard"


def check_chargeback_threshold(merchant_id: str, state) -> dict | None:
    """
    Checks if the merchant's chargeback_ratio exceeds the threshold for its MCC risk.
    Returns a dict describing the breach if exceeded, None otherwise.
    high MCC: 0.5% threshold (-25 pts + warning)
    low MCC: 1.5% threshold (-25 pts)
    standard MCC: 1.0% threshold (-25 pts)
    """
    merchant = state.merchants.get(merchant_id)
    if merchant is None:
        return None
    risk = get_mcc_risk(merchant.mcc)
    threshold = CHARGEBACK_THRESHOLDS[risk]
    if merchant.chargeback_ratio > threshold:
        return {
            "exceeded": True,
            "merchant_id": merchant_id,
            "risk": risk,
            "threshold": threshold,
            "current_ratio": merchant.chargeback_ratio,
            "warning": risk == "high",
        }
    return None


def validate_merchant(merchant_id: str, state):
    """
    Returns the Merchant if found and registered with the acquirer.
    Raises ValueError if the merchant_id is unknown or unregistered.
    """
    merchant = state.merchants.get(merchant_id)
    if merchant is None:
        raise ValueError(f"Merchant {merchant_id!r} not found")
    if state.acquirer and merchant_id not in state.acquirer.merchant_accounts:
        raise ValueError(
            f"Merchant {merchant_id!r} is not registered with acquirer "
            f"{state.acquirer.acquirer_id!r}"
        )
    return merchant


def add_authorized_transaction(merchant_id: str, transaction_id: str, amount: float, state) -> None:
    """Appends transaction_id to the merchant's authorized_transactions, updates batch_summary and audit trail."""
    merchant = state.merchants.get(merchant_id)
    if merchant:
        merchant.authorized_transactions.append(transaction_id)
        merchant.batch_summary["total_authorized"] = round(
            merchant.batch_summary.get("total_authorized", 0.0) + amount, 2
        )
        merchant.batch_summary["transaction_count"] = (
            merchant.batch_summary.get("transaction_count", 0) + 1
        )
    txn = state.transactions.get(transaction_id)
    if txn:
        txn.audit_trail.append({
            "agent": "merchant",
            "action": "transaction_added_to_batch",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "merchant_id": merchant_id,
        })


def capture_transaction(merchant_id: str, transaction_id: str, amount: float, state) -> None:
    """Updates batch_summary.total_captured and appends a transaction_captured audit entry."""
    merchant = state.merchants.get(merchant_id)
    if merchant:
        merchant.batch_summary["total_captured"] = round(
            merchant.batch_summary.get("total_captured", 0.0) + amount, 2
        )
    txn = state.transactions.get(transaction_id)
    if txn:
        txn.audit_trail.append({
            "agent": "merchant",
            "action": "transaction_captured",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "merchant_id": merchant_id,
        })


def record_settlement(merchant_id: str, amount: float, state) -> None:
    """Updates batch_summary.total_settled when a transaction is settled."""
    merchant = state.merchants.get(merchant_id)
    if merchant:
        merchant.batch_summary["total_settled"] = round(
            merchant.batch_summary.get("total_settled", 0.0) + amount, 2
        )


def get_batch(merchant_id: str, state) -> list[str]:
    """
    Returns all authorized transaction IDs for the merchant's current batch.
    Implemented in Phase 3b.
    """
    ...
