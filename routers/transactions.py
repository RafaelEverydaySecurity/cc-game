from uuid import uuid4
from datetime import datetime
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, field_validator
from data.seed import state
from models.transaction import Transaction, ReviewQueueItem
import agents.consumer as consumer_agent
import agents.merchant as merchant_agent
import agents.acquirer as acquirer_agent
import agents.network as network_agent
import agents.issuer as issuer_agent
import agents.scoring as scoring_agent
import agents.events as events_agent
import agents.fraud_detector as fraud_detector
import agents.adaptive_learning as adaptive_learning_agent


router = APIRouter(prefix="/transactions", tags=["transactions"])
clearing_router = APIRouter(tags=["clearing"])
debug_router = APIRouter(prefix="/debug", tags=["debug"])


def _ts() -> str:
    return datetime.utcnow().isoformat() + "Z"


def _is_fraud_token(payment_token: str) -> bool:
    """True if this token is currently claimed by any fraudulent consumer."""
    return any(fc.payment_token == payment_token for fc in state.fraudulent_consumers.values())


class AuthorizeRequest(BaseModel):
    payment_token: str
    merchant_id: str
    amount: float
    currency: str = "USD"

    @field_validator("amount")
    @classmethod
    def amount_must_be_positive(cls, v):
        if v <= 0:
            raise ValueError("amount must be greater than 0")
        return v

    @field_validator("payment_token")
    @classmethod
    def token_must_not_be_empty(cls, v):
        if not v.strip():
            raise ValueError("payment_token must not be empty")
        return v

    @field_validator("merchant_id")
    @classmethod
    def merchant_id_must_not_be_empty(cls, v):
        if not v.strip():
            raise ValueError("merchant_id must not be empty")
        return v


@debug_router.get("/transactions")
def debug_transactions():
    """Returns all transaction IDs and their current status from state.transactions."""
    return {
        "count": len(state.transactions),
        "transactions": {
            txn_id: {"status": txn.status, "amount": txn.amount, "merchant_id": txn.merchant_id}
            for txn_id, txn in state.transactions.items()
        },
    }


@router.post("/authorize")
def authorize_transaction(body: AuthorizeRequest):
    """
    Orchestrates the full 5-agent authorization flow:
      Consumer → Merchant → Acquirer → Network → Issuer

    Consumer events fire after token validation:
      5% big_spender (amount ×1.5, +5 pts)
      4% suspicious_activity (immediate decline, -5 pts)
      3% loyal_customer (+3 pts)
    """
    now = datetime.utcnow().isoformat() + "Z"
    audit_trail: list[dict] = []

    # ── Step 1: Consumer ──────────────────────────────────────────────────────
    try:
        consumer = consumer_agent.validate_token(body.payment_token, state)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    audit_trail.append({
        "agent": "consumer",
        "action": "token_validated",
        "timestamp": now,
        "consumer_id": consumer.consumer_id,
    })

    # ── Step 2: Merchant ──────────────────────────────────────────────────────
    try:
        merchant = merchant_agent.validate_merchant(body.merchant_id, state)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    audit_trail.append({
        "agent": "merchant",
        "action": "merchant_validated",
        "timestamp": now,
        "merchant_id": merchant.merchant_id,
        "mcc": merchant.mcc,
    })

    # ── Step 3: Acquirer ──────────────────────────────────────────────────────
    if state.acquirer is None:
        raise HTTPException(status_code=503, detail="No acquirer configured")
    try:
        acquirer = acquirer_agent.validate_acquirer(state.acquirer.acquirer_id, state)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    audit_trail.append({
        "agent": "acquirer",
        "action": "acquirer_validated",
        "timestamp": now,
        "acquirer_id": acquirer.acquirer_id,
    })

    # ── Step 4: Network routes to issuer ─────────────────────────────────────
    if state.network is None:
        raise HTTPException(status_code=503, detail="No network configured")
    issuer_id = network_agent.route_to_issuer(body.payment_token, state)
    if not issuer_id:
        raise HTTPException(
            status_code=400,
            detail=f"No route to issuer for BIN {body.payment_token[:6]!r}",
        )
    audit_trail.append({
        "agent": "network",
        "action": "routed_to_issuer",
        "timestamp": now,
        "bin_prefix": body.payment_token[:6],
        "issuer_id": issuer_id,
    })

    # ── Fraud detection (runs against existing history before txn is stored) ──
    fraud_assessment = fraud_detector.calculate_risk_score(
        body.payment_token, body.amount, body.merchant_id, state
    )
    is_fraud = _is_fraud_token(body.payment_token)

    if fraud_assessment["recommendation"] == "decline":
        transaction_id = f"TXN-{uuid4().hex[:8].upper()}"
        transaction = Transaction(
            transaction_id=transaction_id,
            consumer_id=consumer.consumer_id,
            merchant_id=merchant.merchant_id,
            acquirer_id=acquirer.acquirer_id,
            network_id=state.network.network_id,
            issuer_id=issuer_id,
            payment_token=body.payment_token,
            amount=body.amount,
            currency=body.currency,
            mcc=merchant.mcc,
            status="declined",
            decline_code="05",
            decline_reason="fraud_detection",
            created_at=now,
            updated_at=now,
            audit_trail=audit_trail,
        )
        state.transactions[transaction_id] = transaction
        state.fraud_stats["total_fraud_blocked"] += 1
        if is_fraud:
            scoring_agent.award_points(
                "fraud_blocked", 100, "Fraud attempt correctly blocked by detection", state
            )
            adaptive_learning_agent.record_correct_decision(
                "fraud_blocked", fraud_assessment["risk_score"], fraud_assessment["signals"], state
            )
            fd_points = 100
        else:
            scoring_agent.award_points(
                "false_positive", -50, "Legitimate transaction incorrectly blocked", state
            )
            adaptive_learning_agent.record_incorrect_decision(
                "false_positive", fraud_assessment["risk_score"], fraud_assessment["signals"], state
            )
            state.fraud_stats["total_false_positives"] += 1
            fd_points = -50
        return {
            "transaction_id": transaction_id,
            "status": "declined",
            "fraud_detected": True,
            "risk_score": fraud_assessment["risk_score"],
            "signals": fraud_assessment["signals"],
            "response_code": "05",
            "message": "Declined by fraud detection",
            "score": state.score,
            "rank": scoring_agent.get_rank(state.score),
            "points_earned": fd_points,
            "timestamp": _ts(),
        }

    # ── Review queue path (medium-risk: 30 ≤ score < threshold) ─────────────────
    if fraud_assessment["recommendation"] == "review":
        transaction_id = f"TXN-{uuid4().hex[:8].upper()}"
        transaction = Transaction(
            transaction_id=transaction_id,
            consumer_id=consumer.consumer_id,
            merchant_id=merchant.merchant_id,
            acquirer_id=acquirer.acquirer_id,
            network_id=state.network.network_id,
            issuer_id=issuer_id,
            payment_token=body.payment_token,
            amount=body.amount,
            currency=body.currency,
            mcc=merchant.mcc,
            status="pending_review",
            created_at=now,
            updated_at=now,
            audit_trail=audit_trail,
        )
        state.transactions[transaction_id] = transaction

        review_id = f"REV-{uuid4().hex[:8].upper()}"
        review_item = ReviewQueueItem(
            review_id=review_id,
            transaction_id=transaction_id,
            payment_token=body.payment_token,
            merchant_id=body.merchant_id,
            amount=body.amount,
            risk_score=fraud_assessment["risk_score"],
            signals=fraud_assessment["signals"],
            status="pending",
            queued_at=_ts(),
        )
        state.review_queue[review_id] = review_item

        return {
            "transaction_id": transaction_id,
            "status": "pending_review",
            "review_id": review_id,
            "risk_score": fraud_assessment["risk_score"],
            "signals": fraud_assessment["signals"],
            "message": "Transaction flagged for manual review",
            "score": state.score,
            "points_earned": 0,
            "timestamp": _ts(),
        }

    # ── Build and store transaction record ────────────────────────────────────
    transaction_id = f"TXN-{uuid4().hex[:8].upper()}"
    transaction = Transaction(
        transaction_id=transaction_id,
        consumer_id=consumer.consumer_id,
        merchant_id=merchant.merchant_id,
        acquirer_id=acquirer.acquirer_id,
        network_id=state.network.network_id,
        issuer_id=issuer_id,
        payment_token=body.payment_token,
        amount=body.amount,
        currency=body.currency,
        mcc=merchant.mcc,
        status="pending",
        created_at=now,
        updated_at=now,
        audit_trail=audit_trail,
    )
    state.transactions[transaction_id] = transaction

    # ── Consumer events ───────────────────────────────────────────────────────
    consumer_event = events_agent.check_consumer_events(state)

    if consumer_event:
        now_e = datetime.utcnow().isoformat() + "Z"
        if consumer_event["event"] == "suspicious_activity":
            transaction.status = "declined"
            transaction.decline_code = "05"
            transaction.decline_reason = consumer_event["message"]
            transaction.updated_at = now_e
            transaction.audit_trail.append({
                "agent": "events",
                "action": "consumer_event",
                "event": consumer_event["event"],
                "message": consumer_event["message"],
                "points": consumer_event["points"],
                "timestamp": now_e,
            })
            # Congestion still increments for suspicious_activity declines
            congestion = network_agent.update_congestion(state)
            if congestion["penalty_points"] != 0:
                scoring_agent.award_points(
                    "network_congestion_penalty", congestion["penalty_points"],
                    f"Network {congestion['status']}: congestion level {congestion['congestion_level']}", state,
                )
            return {
                "transaction_id": transaction_id,
                "status": "declined",
                "auth_code": None,
                "amount": transaction.amount,
                "merchant_name": merchant.merchant_name,
                "response_code": "05",
                "message": consumer_event["message"],
                "premium_card": False,
                "partial_auth": False,
                "requested_amount": None,
                "approved_amount": None,
                "event": consumer_event,
                "audit_trail": transaction.audit_trail,
                "score": state.score,
                "rank": scoring_agent.get_rank(state.score),
                "points_earned": consumer_event["points"],
                "timestamp": _ts(),
            }
        elif consumer_event["event"] == "big_spender":
            transaction.amount = round(body.amount * 1.5, 2)
            transaction.audit_trail.append({
                "agent": "events",
                "action": "consumer_event",
                "event": consumer_event["event"],
                "message": consumer_event["message"],
                "points": consumer_event["points"],
                "original_amount": body.amount,
                "new_amount": transaction.amount,
                "timestamp": now_e,
            })
        else:
            transaction.audit_trail.append({
                "agent": "events",
                "action": "consumer_event",
                "event": consumer_event["event"],
                "message": consumer_event["message"],
                "points": consumer_event["points"],
                "timestamp": now_e,
            })

    # ── Step 5: Issuer makes the approve/decline decision ─────────────────────
    decision = issuer_agent.authorize(transaction_id, state)

    # ── Step 6: Apply decision and award points ───────────────────────────────
    updated_now = datetime.utcnow().isoformat() + "Z"

    if decision["response_code"] == "00":
        transaction.status = "authorized"
        transaction.auth_code = decision["auth_code"]
        merchant_agent.add_authorized_transaction(merchant.merchant_id, transaction_id, transaction.amount, state)
        consumer_agent.record_purchase(consumer.consumer_id, transaction_id, state)
        network_agent.log_transaction(transaction_id, state)
        if is_fraud:
            points_earned = -500
            scoring_agent.award_points(
                "fraud_missed", -500,
                "Fraud attempt slipped through detection — transaction approved", state,
            )
            adaptive_learning_agent.record_incorrect_decision(
                "fraud_missed", fraud_assessment["risk_score"], fraud_assessment["signals"], state
            )
        else:
            points_earned = 10
            scoring_agent.award_points(
                "authorization_approved", 10, "Successful authorization", state,
            )
            adaptive_learning_agent.record_correct_decision(
                "legitimate_approved", fraud_assessment["risk_score"], fraud_assessment["signals"], state
            )
    elif decision["response_code"] in ("05", "65"):
        transaction.status = "declined"
        transaction.decline_code = decision["response_code"]
        transaction.decline_reason = decision.get("reason", decision["message"])
        points_earned = -5
        scoring_agent.award_points(
            "authorization_declined_fraud", -5,
            f"Declined: {decision['message']}", state,
        )
    else:
        transaction.status = "declined"
        transaction.decline_code = decision["response_code"]
        transaction.decline_reason = decision.get("reason", decision["message"])
        points_earned = -2
        scoring_agent.award_points(
            "authorization_declined", -2,
            f"Declined: {decision['message']}", state,
        )

    transaction.updated_at = updated_now

    # ── Network congestion update (every auth attempt) ────────────────────────
    congestion = network_agent.update_congestion(state)
    if congestion["penalty_points"] != 0:
        scoring_agent.award_points(
            "network_congestion_penalty", congestion["penalty_points"],
            f"Network {congestion['status']}: congestion level {congestion['congestion_level']}", state,
        )
        points_earned += congestion["penalty_points"]

    # ── Step 7: Return response ───────────────────────────────────────────────
    return {
        "transaction_id": transaction_id,
        "status": transaction.status,
        "auth_code": transaction.auth_code,
        "amount": transaction.amount,
        "merchant_name": merchant.merchant_name,
        "response_code": decision["response_code"],
        "message": decision["message"],
        "premium_card": decision.get("premium_card", False),
        "partial_auth": decision.get("partial_auth", False),
        "requested_amount": decision.get("requested_amount"),
        "approved_amount": decision.get("approved_amount"),
        "fraud_detected": False,
        "risk_score": fraud_assessment["risk_score"],
        "signals": fraud_assessment["signals"],
        "recommendation": fraud_assessment["recommendation"],
        "event": consumer_event,
        "audit_trail": transaction.audit_trail,
        "score": state.score,
        "rank": scoring_agent.get_rank(state.score),
        "points_earned": points_earned,
        "timestamp": _ts(),
    }


@router.post("/{transaction_id}/capture")
def capture_transaction(transaction_id: str):
    transaction = state.transactions.get(transaction_id)
    if transaction is None:
        raise HTTPException(status_code=404, detail=f"Transaction {transaction_id!r} not found")

    if transaction.status != "authorized":
        scoring_agent.award_points(
            "wrong_status", -1,
            f"Attempted capture on {transaction.status!r} transaction", state,
        )
        raise HTTPException(
            status_code=400,
            detail=f"Transaction cannot be captured — current status: {transaction.status}",
        )

    if state.issuer is None:
        raise HTTPException(status_code=503, detail="Issuer not configured")

    hold = next(
        (h for h in state.issuer.authorization_holds if h["transaction_id"] == transaction_id),
        None,
    )
    if hold is None:
        raise HTTPException(status_code=400, detail="Authorization hold has expired")

    expires_at = datetime.fromisoformat(hold["expires_at"].rstrip("Z"))
    if datetime.utcnow() > expires_at:
        raise HTTPException(status_code=400, detail="Authorization hold has expired")

    merchant = state.merchants.get(transaction.merchant_id)
    merchant_agent.capture_transaction(transaction.merchant_id, transaction_id, transaction.amount, state)

    transaction.status = "captured"
    transaction.updated_at = datetime.utcnow().isoformat() + "Z"

    # ── Merchant events ───────────────────────────────────────────────────────
    merchant_event = events_agent.check_merchant_events(state)

    if merchant_event:
        now_e = datetime.utcnow().isoformat() + "Z"
        if merchant_event["event"] == "terminal_error":
            # Reverse the capture — status back to authorized
            transaction.status = "authorized"
            transaction.updated_at = datetime.utcnow().isoformat() + "Z"
            transaction.audit_trail.append({
                "agent": "events",
                "action": "merchant_event",
                "event": merchant_event["event"],
                "message": merchant_event["message"],
                "points": merchant_event["points"],
                "timestamp": now_e,
            })
            raise HTTPException(status_code=400, detail=merchant_event["message"])

        if merchant_event["event"] == "chargeback_threat":
            merchant_obj = state.merchants.get(transaction.merchant_id)
            if merchant_obj:
                merchant_obj.chargeback_ratio = round(merchant_obj.chargeback_ratio + 0.005, 4)

        transaction.audit_trail.append({
            "agent": "events",
            "action": "merchant_event",
            "event": merchant_event["event"],
            "message": merchant_event["message"],
            "points": merchant_event["points"],
            "timestamp": now_e,
        })

    # ── Score capture points (only after confirmed not terminal_error) ────────
    age_hours = (
        datetime.utcnow() - datetime.fromisoformat(transaction.created_at.rstrip("Z"))
    ).total_seconds() / 3600

    if age_hours <= 24:
        points_earned = 5
        scoring_agent.award_points(
            "capture_24h", 5, "Capture within 24h of authorization", state,
        )
    else:
        points_earned = 2
        scoring_agent.award_points(
            "capture_7d", 2, "Capture within 7-day window", state,
        )

    # ── Chargeback threshold check ────────────────────────────────────────────
    chargeback_warning = merchant_agent.check_chargeback_threshold(transaction.merchant_id, state)
    if chargeback_warning:
        scoring_agent.award_points(
            "chargeback_threshold_exceeded", -25,
            f"Chargeback ratio {chargeback_warning['current_ratio']:.3f} exceeds "
            f"{chargeback_warning['risk']} threshold {chargeback_warning['threshold']:.3f}", state,
        )
        points_earned += -25

    return {
        "transaction_id": transaction_id,
        "status": "captured",
        "amount": transaction.amount,
        "merchant_name": merchant.merchant_name if merchant else transaction.merchant_id,
        "message": "Transaction captured and added to settlement batch",
        "chargeback_warning": chargeback_warning,
        "event": merchant_event,
        "audit_trail": transaction.audit_trail,
        "score": state.score,
        "rank": scoring_agent.get_rank(state.score),
        "points_earned": points_earned,
        "timestamp": _ts(),
    }


@router.post("/{transaction_id}/void")
def void_transaction(transaction_id: str):
    transaction = state.transactions.get(transaction_id)
    if transaction is None:
        raise HTTPException(status_code=404, detail=f"Transaction {transaction_id!r} not found")

    if transaction.status != "authorized":
        scoring_agent.award_points(
            "wrong_status", -1,
            f"Attempted void on {transaction.status!r} transaction", state,
        )
        raise HTTPException(
            status_code=400,
            detail=f"Transaction cannot be voided — current status: {transaction.status}",
        )

    merchant = state.merchants.get(transaction.merchant_id)

    issuer_agent.release_hold(transaction_id, state)

    now = datetime.utcnow().isoformat() + "Z"
    transaction.audit_trail.append({
        "agent": "merchant",
        "action": "transaction_voided",
        "timestamp": now,
        "merchant_id": transaction.merchant_id,
    })

    transaction.status = "voided"
    transaction.updated_at = now

    account = state.issuer.consumer_accounts.get(transaction.consumer_id) if state.issuer else None

    scoring_agent.award_points("void_success", 2, "Clean cancellation — hold released", state)

    return {
        "transaction_id": transaction_id,
        "status": "voided",
        "amount": transaction.amount,
        "merchant_name": merchant.merchant_name if merchant else transaction.merchant_id,
        "message": "Transaction voided and hold released",
        "available_credit_restored": account.available_credit if account else None,
        "audit_trail": transaction.audit_trail,
        "score": state.score,
        "rank": scoring_agent.get_rank(state.score),
        "points_earned": 2,
        "timestamp": _ts(),
    }


# ── Clearing ──────────────────────────────────────────────────────────────────

@clearing_router.post("/batch/clear")
def clear_batch():
    if state.network is None or state.issuer is None or state.acquirer is None:
        raise HTTPException(status_code=503, detail="Game state not fully seeded")

    captured = [t for t in state.transactions.values() if t.status == "captured"]
    if not captured:
        raise HTTPException(status_code=400, detail="No captured transactions to clear")

    batch_id = f"BATCH-{uuid4().hex[:8].upper()}"
    total_amount = 0.0
    total_interchange = 0.0
    total_assessment = 0.0
    any_premium_applied = False

    for txn in captured:
        premium_applied = network_agent.interchange_premium_applies(txn.amount)
        if premium_applied:
            any_premium_applied = True
        interchange_fee = network_agent.calculate_interchange(txn.mcc, txn.amount, state)
        assessment_fee = network_agent.calculate_assessment(txn.amount, state)
        now = datetime.utcnow().isoformat() + "Z"

        txn.audit_trail.append({
            "agent": "network",
            "action": "transaction_cleared",
            "timestamp": now,
            "interchange_fee": interchange_fee,
            "assessment_fee": assessment_fee,
        })

        issuer_agent.post_transaction(txn.consumer_id, txn.transaction_id, txn.amount, state)

        txn.interchange_fee = interchange_fee
        txn.assessment_fee = assessment_fee
        txn.status = "cleared"
        txn.updated_at = datetime.utcnow().isoformat() + "Z"

        total_amount = round(total_amount + txn.amount, 2)
        total_interchange = round(total_interchange + interchange_fee, 4)
        total_assessment = round(total_assessment + assessment_fee, 4)

    scoring_agent.award_points(
        "batch_clear", 15,
        f"Cleared {len(captured)} transaction(s) — batch {batch_id}", state,
    )

    # ── Network events ────────────────────────────────────────────────────────
    network_event = events_agent.check_network_events(state)

    if network_event:
        now_e = datetime.utcnow().isoformat() + "Z"
        if network_event["event"] == "interchange_spike":
            for txn in captured:
                txn.interchange_fee = round((txn.interchange_fee or 0.0) * 2, 4)
            total_interchange = round(total_interchange * 2, 4)
        elif network_event["event"] == "smooth_processing":
            for txn in captured:
                txn.interchange_fee = 0.0
                txn.assessment_fee = 0.0
            total_interchange = 0.0
            total_assessment = 0.0
        # network_congestion: clearing completes, -5 pts already scored in event fn

        for txn in captured:
            txn.audit_trail.append({
                "agent": "events",
                "action": "network_event",
                "event": network_event["event"],
                "message": network_event["message"],
                "points": network_event["points"],
                "timestamp": now_e,
            })

    return {
        "batch_id": batch_id,
        "status": "cleared",
        "transactions_cleared": len(captured),
        "total_amount": total_amount,
        "total_interchange_fees": total_interchange,
        "total_assessment_fees": total_assessment,
        "interchange_premium_applied": any_premium_applied,
        "transactions": [t.model_dump() for t in captured],
        "event": network_event,
        "message": "Batch cleared successfully",
        "score": state.score,
        "rank": scoring_agent.get_rank(state.score),
        "points_earned": 15,
        "timestamp": _ts(),
    }


# ── Settlement ────────────────────────────────────────────────────────────────

@clearing_router.post("/settlement/run")
def run_settlement():
    if state.acquirer is None:
        raise HTTPException(status_code=503, detail="Game state not fully seeded")

    cleared = [t for t in state.transactions.values() if t.status == "cleared"]
    if not cleared:
        raise HTTPException(status_code=400, detail="No cleared transactions to settle")

    settlement_id = f"SET-{uuid4().hex[:8].upper()}"
    mdr = state.acquirer.mdr

    total_issuer_paid = 0.0
    total_network_fees = 0.0
    total_interchange = 0.0
    total_acquirer_received = 0.0
    total_merchant_received = 0.0

    for txn in cleared:
        mdr_fee = round(txn.amount * mdr.rate_pct + mdr.fixed_fee, 4)
        merchant_payout = round(txn.amount - mdr_fee, 4)
        now = datetime.utcnow().isoformat() + "Z"

        acquirer_agent.fund_merchant(txn.merchant_id, merchant_payout, state)
        merchant_agent.record_settlement(txn.merchant_id, txn.amount, state)

        txn.audit_trail.append({
            "agent": "acquirer",
            "action": "merchant_funded",
            "timestamp": now,
            "merchant_id": txn.merchant_id,
            "mdr_fee": mdr_fee,
            "merchant_payout": merchant_payout,
        })
        txn.audit_trail.append({
            "agent": "network",
            "action": "settlement_complete",
            "timestamp": now,
            "settlement_id": settlement_id,
        })

        txn.mdr_fee = mdr_fee
        txn.merchant_payout = merchant_payout
        txn.status = "settled"
        txn.updated_at = now

        fraud_detector.update_merchant_reputation(txn.merchant_id, False, False, state)

        # Refresh behavioral baseline for this token now that the txn is settled
        state.consumer_baselines[txn.payment_token] = (
            fraud_detector.build_consumer_baseline(txn.payment_token, state)
        )

        interchange = txn.interchange_fee or 0.0
        assessment = txn.assessment_fee or 0.0

        total_issuer_paid = round(total_issuer_paid + txn.amount, 2)
        total_network_fees = round(total_network_fees + assessment, 4)
        total_interchange = round(total_interchange + interchange, 4)
        total_acquirer_received = round(total_acquirer_received + txn.amount - interchange, 4)
        total_merchant_received = round(total_merchant_received + merchant_payout, 4)

    scoring_agent.award_points(
        "settlement", 20,
        f"Settled {len(cleared)} transaction(s) — {settlement_id}", state,
    )

    network_agent.reset_congestion(state)

    # ── Issuer events ─────────────────────────────────────────────────────────
    issuer_event = events_agent.check_issuer_events(state)

    if issuer_event:
        now_e = datetime.utcnow().isoformat() + "Z"
        for txn in cleared:
            txn.audit_trail.append({
                "agent": "events",
                "action": "issuer_event",
                "event": issuer_event["event"],
                "message": issuer_event["message"],
                "points": issuer_event["points"],
                "timestamp": now_e,
            })

    return {
        "settlement_id": settlement_id,
        "status": "settled",
        "transactions_settled": len(cleared),
        "net_positions": {
            "issuer_paid": total_issuer_paid,
            "network_fees": total_network_fees,
            "interchange_paid_to_issuer": total_interchange,
            "acquirer_received": total_acquirer_received,
            "merchant_received": total_merchant_received,
        },
        "transactions": [t.model_dump() for t in cleared],
        "event": issuer_event,
        "message": "Settlement complete",
        "score": state.score,
        "rank": scoring_agent.get_rank(state.score),
        "points_earned": 20,
        "timestamp": _ts(),
    }
