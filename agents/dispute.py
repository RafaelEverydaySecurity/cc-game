"""
Dispute agent — pure functions, no state ownership.

Responsibilities:
- Open disputes on settled transactions, issuing provisional credit
- Handle merchant responses (accept chargeback or contest)
- Adjudicate contested disputes as the issuer
"""
from datetime import datetime
from uuid import uuid4
from models.transaction import Dispute
import agents.scoring as scoring_agent
import agents.merchant as merchant_agent


def _now() -> str:
    return datetime.utcnow().isoformat() + "Z"


def open_dispute(transaction_id: str, reason: str, state) -> Dispute:
    txn = state.transactions.get(transaction_id)
    if txn is None:
        raise ValueError(f"Transaction {transaction_id!r} not found")
    if txn.status != "settled":
        raise ValueError("Only settled transactions can be disputed")

    consumer_account = state.issuer.consumer_accounts.get(txn.consumer_id)
    if consumer_account is None:
        raise ValueError(f"Consumer account for {txn.consumer_id!r} not found")

    now = _now()
    dispute_id = "DIS-" + uuid4().hex[:8].upper()

    dispute = Dispute(
        dispute_id=dispute_id,
        transaction_id=transaction_id,
        consumer_id=txn.consumer_id,
        merchant_id=txn.merchant_id,
        amount=txn.amount,
        reason=reason,
        status="open",
        created_at=now,
        updated_at=now,
    )

    consumer_account.available_credit = round(
        consumer_account.available_credit + txn.amount, 2
    )
    dispute.provisional_credit_issued = True

    dispute.audit_trail.append({
        "agent": "issuer",
        "action": "provisional_credit_issued",
        "timestamp": now,
        "consumer_id": txn.consumer_id,
        "amount": txn.amount,
    })

    scoring_agent.award_points(
        "dispute_opened", -5,
        f"Dispute opened on {transaction_id}", state
    )

    state.disputes[dispute_id] = dispute
    return dispute


def merchant_respond(dispute_id: str, response: str, accept: bool, state) -> Dispute:
    dispute = state.disputes.get(dispute_id)
    if dispute is None:
        raise ValueError(f"Dispute {dispute_id!r} not found")
    if dispute.status != "open":
        raise ValueError(f"Dispute is not open (current status: {dispute.status!r})")

    now = _now()
    dispute.merchant_response = response
    dispute.updated_at = now

    if accept:
        dispute.status = "merchant_accepted"
        merchant = state.merchants.get(dispute.merchant_id)
        if merchant:
            merchant.account_balance = round(merchant.account_balance - dispute.amount, 2)
            merchant.chargeback_ratio = round(merchant.chargeback_ratio + 0.001, 4)
        dispute.chargeback_issued = True
        dispute.audit_trail.append({
            "agent": "merchant",
            "action": "chargeback_accepted",
            "timestamp": now,
            "merchant_id": dispute.merchant_id,
            "amount": dispute.amount,
        })
        scoring_agent.award_points(
            "chargeback_issued", -10,
            f"Merchant accepted chargeback on dispute {dispute_id}", state
        )
    else:
        dispute.status = "merchant_contested"
        dispute.audit_trail.append({
            "agent": "merchant",
            "action": "dispute_contested",
            "timestamp": now,
            "merchant_id": dispute.merchant_id,
        })

    return dispute


def adjudicate(dispute_id: str, found_for_consumer: bool, state) -> Dispute:
    dispute = state.disputes.get(dispute_id)
    if dispute is None:
        raise ValueError(f"Dispute {dispute_id!r} not found")
    if dispute.status != "merchant_contested":
        raise ValueError(
            f"Dispute cannot be adjudicated (current status: {dispute.status!r})"
        )

    now = _now()
    dispute.updated_at = now

    if found_for_consumer:
        dispute.status = "resolved_consumer"
        dispute.issuer_decision = "found_for_consumer"

        merchant = state.merchants.get(dispute.merchant_id)
        if merchant:
            merchant.account_balance = round(merchant.account_balance - dispute.amount, 2)
            merchant.chargeback_ratio = round(merchant.chargeback_ratio + 0.001, 4)
        dispute.chargeback_issued = True

        dispute.audit_trail.append({
            "agent": "issuer",
            "action": "chargeback_issued",
            "timestamp": now,
            "merchant_id": dispute.merchant_id,
            "amount": dispute.amount,
        })

        scoring_agent.award_points(
            "chargeback_resolved_consumer", -15,
            f"Dispute {dispute_id} resolved for consumer", state
        )

        warning = merchant_agent.check_chargeback_threshold(dispute.merchant_id, state)
        if warning:
            scoring_agent.award_points(
                "chargeback_threshold_exceeded", -25,
                f"Merchant {dispute.merchant_id} exceeded chargeback threshold", state
            )
            dispute.audit_trail.append({
                "agent": "merchant",
                "action": "chargeback_threshold_exceeded",
                "timestamp": now,
                "merchant_id": dispute.merchant_id,
                "chargeback_ratio": warning["current_ratio"],
                "threshold": warning["threshold"],
            })

    else:
        dispute.status = "resolved_merchant"
        dispute.issuer_decision = "found_for_merchant"

        consumer_account = state.issuer.consumer_accounts.get(dispute.consumer_id)
        if consumer_account:
            consumer_account.available_credit = round(
                consumer_account.available_credit - dispute.amount, 2
            )

        dispute.audit_trail.append({
            "agent": "issuer",
            "action": "provisional_credit_reversed",
            "timestamp": now,
            "consumer_id": dispute.consumer_id,
            "amount": dispute.amount,
        })

        scoring_agent.award_points(
            "dispute_won_by_merchant", 10,
            f"Dispute {dispute_id} resolved for merchant", state
        )

    return dispute
