"""
Issuer agent — pure functions, no state ownership.

The Issuer is the ONLY agent that approves or declines a transaction.

Responsibilities:
- Look up a consumer account by card token
- Run the full authorization decision pipeline (card status, credit, velocity, fraud)
- Place and release authorization holds
- (Phase 3b+) Post cleared transactions to cardholder accounts
"""
import random
import string
from datetime import datetime, timedelta


RESPONSE_MESSAGES = {
    "00": "Approved",
    "05": "Do not honor",
    "14": "Invalid card number",
    "51": "Insufficient funds",
    "54": "Expired card",
    "61": "Exceeds withdrawal limit",
    "65": "Exceeds velocity limit",
    "91": "Issuer unavailable",
}


def get_account_by_token(payment_token: str, state):
    """
    Returns (consumer_id, ConsumerAccount) for a matching card token.
    Returns (None, None) if not found.
    """
    if state.issuer is None:
        return None, None
    for consumer_id, account in state.issuer.consumer_accounts.items():
        if account.card_token == payment_token:
            return consumer_id, account
    return None, None


def _count_recent_transactions(consumer_id: str, hours: int, state) -> int:
    """Counts non-declined transactions for a consumer in the last N hours."""
    cutoff = datetime.utcnow() - timedelta(hours=hours)
    count = 0
    for txn in state.transactions.values():
        if (txn.consumer_id == consumer_id
                and txn.status == "authorized"
                and datetime.fromisoformat(txn.created_at.rstrip("Z")) > cutoff):
            count += 1
    return count


def authorize(transaction_id: str, state) -> dict:
    """
    The sole decision-maker for every transaction.

    Runs checks in order:
      1. Card token lookup
      2. Card status (blocked/expired/lost/stolen → decline)
      3. Available credit (< amount → 51, unless excess ≤20% → partial auth)
      4. Velocity (>= 5 authorized txns in last 24h → 65)
      5. Fraud score (> 0.85, or > 0.92 for premium cards with credit_limit >= 10000 → 05)
      6. Approve: generate auth_code, place hold, record to issuer

    Returns a dict with response_code, message, premium_card, and auth_code (on approval).
    Partial auth sets partial_auth=True, requested_amount, approved_amount in the response.
    Updates transaction.authorization_hold and issuer.authorization_holds on approval.
    Does NOT place a hold on decline.
    """
    transaction = state.transactions.get(transaction_id)
    if transaction is None:
        return {
            "response_code": "91",
            "message": RESPONSE_MESSAGES["91"],
            "premium_card": False,
        }

    now = datetime.utcnow().isoformat() + "Z"

    # Step 1: Look up consumer account by payment token
    consumer_id, account = get_account_by_token(transaction.payment_token, state)
    if account is None:
        transaction.audit_trail.append({
            "agent": "issuer",
            "action": "declined",
            "timestamp": now,
            "response_code": "14",
            "reason": "Card not found in issuer accounts",
        })
        return {
            "response_code": "14",
            "message": RESPONSE_MESSAGES["14"],
            "reason": "Card not found in issuer accounts",
            "premium_card": False,
        }

    is_premium = account.credit_limit >= 10000.0
    fraud_threshold = 0.92 if is_premium else 0.85

    def _decline(code: str, reason: str) -> dict:
        transaction.audit_trail.append({
            "agent": "issuer",
            "action": "declined",
            "timestamp": now,
            "response_code": code,
            "reason": reason,
        })
        return {
            "response_code": code,
            "message": RESPONSE_MESSAGES.get(code, reason),
            "reason": reason,
            "premium_card": is_premium,
        }

    # Step 2: Card status check
    if account.card_status != "active":
        code = "54" if account.card_status == "expired" else "05"
        return _decline(code, f"Card status is '{account.card_status}'")

    # Step 3: Available credit check with partial authorization support
    requested_amount = transaction.amount
    partial_auth = False
    if account.available_credit < requested_amount:
        excess = requested_amount - account.available_credit
        if excess / requested_amount <= 0.20:
            partial_auth = True  # approve for available_credit
        else:
            return _decline(
                "51",
                f"Available credit ${account.available_credit:.2f} is less than "
                f"requested ${requested_amount:.2f}",
            )

    # Step 4: Velocity check — more than 5 authorized transactions in last 24 hours
    velocity = _count_recent_transactions(consumer_id, 24, state)
    if velocity >= 5:
        return _decline("65", f"Velocity limit: {velocity} authorized transactions in last 24h")

    # Step 5: Fraud score check (premium cards use higher threshold)
    if account.fraud_score > fraud_threshold:
        return _decline(
            "05",
            f"Fraud score {account.fraud_score:.2f} exceeds threshold {fraud_threshold:.2f}",
        )

    # Step 6: All checks passed — approve
    auth_code = "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
    hold_expires_at = (datetime.utcnow() + timedelta(days=7)).isoformat() + "Z"

    if partial_auth:
        approved_amount = round(account.available_credit, 2)
        transaction.amount = approved_amount
        account.available_credit = 0.0
    else:
        approved_amount = requested_amount
        account.available_credit = round(account.available_credit - requested_amount, 2)

    state.issuer.authorization_holds.append({
        "transaction_id": transaction_id,
        "consumer_id": consumer_id,
        "amount": transaction.amount,
        "merchant_id": transaction.merchant_id,
        "placed_at": now,
        "expires_at": hold_expires_at,
    })
    transaction.authorization_hold = transaction.amount

    if partial_auth:
        transaction.audit_trail.append({
            "agent": "issuer",
            "action": "partial_authorization_approved",
            "timestamp": now,
            "response_code": "00",
            "auth_code": auth_code,
            "requested_amount": requested_amount,
            "approved_amount": approved_amount,
            "available_credit_after_hold": account.available_credit,
            "hold_expires_at": hold_expires_at,
        })
    else:
        transaction.audit_trail.append({
            "agent": "issuer",
            "action": "approved",
            "timestamp": now,
            "response_code": "00",
            "auth_code": auth_code,
            "available_credit_after_hold": account.available_credit,
            "hold_expires_at": hold_expires_at,
        })

    result = {
        "response_code": "00",
        "auth_code": auth_code,
        "message": RESPONSE_MESSAGES["00"],
        "reason": "Approved",
        "premium_card": is_premium,
        "partial_auth": partial_auth,
    }
    if partial_auth:
        result["requested_amount"] = requested_amount
        result["approved_amount"] = approved_amount
    return result


def place_hold(consumer_id: str, transaction_id: str, amount: float,
               merchant_id: str, expires_at: str, state) -> None:
    """
    Reduces available_credit by amount and records an authorization hold.
    Called directly by authorize in Phase 3a; exposed separately for Phase 3b void/expiry.
    """
    ...


def release_hold(transaction_id: str, state) -> None:
    """Removes an authorization hold and restores available_credit."""
    if state.issuer is None:
        return
    holds = state.issuer.authorization_holds
    hold = next((h for h in holds if h["transaction_id"] == transaction_id), None)
    if hold is None:
        return

    consumer_id = hold["consumer_id"]
    amount = hold["amount"]
    account = state.issuer.consumer_accounts.get(consumer_id)
    if account:
        account.available_credit = round(account.available_credit + amount, 2)

    state.issuer.authorization_holds = [
        h for h in holds if h["transaction_id"] != transaction_id
    ]

    now = datetime.utcnow().isoformat() + "Z"
    txn = state.transactions.get(transaction_id)
    if txn:
        txn.audit_trail.append({
            "agent": "issuer",
            "action": "hold_released",
            "timestamp": now,
            "consumer_id": consumer_id,
            "amount_restored": amount,
        })


def post_transaction(consumer_id: str, transaction_id: str, amount: float, state) -> None:
    """Converts an authorization hold to a posted transaction during clearing."""
    if state.issuer is None:
        return

    state.issuer.authorization_holds = [
        h for h in state.issuer.authorization_holds if h["transaction_id"] != transaction_id
    ]

    account = state.issuer.consumer_accounts.get(consumer_id)
    if account:
        account.current_balance = round(account.current_balance + amount, 2)

    now = datetime.utcnow().isoformat() + "Z"
    state.issuer.posted_transactions.append({
        "transaction_id": transaction_id,
        "consumer_id": consumer_id,
        "amount": amount,
        "posted_at": now,
    })

    txn = state.transactions.get(transaction_id)
    if txn:
        txn.audit_trail.append({
            "agent": "issuer",
            "action": "hold_converted_to_posted",
            "timestamp": now,
            "consumer_id": consumer_id,
            "amount": amount,
        })
