"""
Consumer agent — pure functions, no state ownership.

Responsibilities:
- Validate payment tokens and account status
- Record purchases to purchase_history
- (Phase 4+) Initiate dispute flow
"""
from datetime import datetime


def validate_token(payment_token: str, state):
    """
    Returns the Consumer if the token is valid and account_status is active.
    Raises ValueError if the token is not found or the account is blocked/closed.
    """
    for consumer in state.consumers.values():
        if consumer.payment_token == payment_token:
            if consumer.account_status != "active":
                raise ValueError(
                    f"Account {consumer.consumer_id} is {consumer.account_status}"
                )
            return consumer
    raise ValueError("No consumer found for the provided payment token")


def get_consumer_by_token(payment_token: str, state):
    """Returns the Consumer whose payment_token matches, or None."""
    for consumer in state.consumers.values():
        if consumer.payment_token == payment_token:
            return consumer
    return None


def record_purchase(consumer_id: str, transaction_id: str, state) -> None:
    """Appends transaction_id to the consumer's purchase_history and updates audit trail."""
    consumer = state.consumers.get(consumer_id)
    if consumer:
        consumer.purchase_history.append(transaction_id)
    txn = state.transactions.get(transaction_id)
    if txn:
        txn.audit_trail.append({
            "agent": "consumer",
            "action": "purchase_recorded",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "consumer_id": consumer_id,
        })
