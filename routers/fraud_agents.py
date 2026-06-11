from uuid import uuid4
from datetime import datetime
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from data.seed import state, ISSUER_PROFILES
from models.transaction import Transaction, ReviewQueueItem
import agents.consumer as consumer_agent
import agents.merchant as merchant_agent
import agents.acquirer as acquirer_agent
import agents.network as network_agent
import agents.issuer as issuer_agent
import agents.fraudster as fraudster_agent
import agents.fraud_detector as fraud_detector
import agents.scoring as scoring_agent
import agents.adaptive_learning as adaptive_learning_agent


router = APIRouter(prefix="/fraud", tags=["fraud"])


def _ts() -> str:
    return datetime.utcnow().isoformat() + "Z"


class InjectConsumerRequest(BaseModel):
    fraud_profile: str


class InjectMerchantRequest(BaseModel):
    fraud_type: str


class FraudAttemptRequest(BaseModel):
    fraudulent_consumer_id: str
    merchant_id: str


class ThresholdRequest(BaseModel):
    threshold: int


class IssuerProfileRequest(BaseModel):
    profile_name: str


def _threshold_profile(threshold: int) -> str:
    if threshold <= 30:
        return "aggressive — high false positive risk"
    if threshold <= 60:
        return "balanced"
    if threshold <= 80:
        return "conservative — fraud may slip through"
    return "permissive — high fraud risk"


def _is_fraud_token(payment_token: str) -> bool:
    """True if this token is currently claimed by any fraudulent consumer."""
    return any(fc.payment_token == payment_token for fc in state.fraudulent_consumers.values())


@router.post("/consumer/inject")
def inject_fraudulent_consumer(body: InjectConsumerRequest):
    try:
        fc = fraudster_agent.create_fraudulent_consumer(body.fraud_profile, state)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {
        "fraudulent_consumer_id": fc.fraudulent_consumer_id,
        "payment_token": fc.payment_token,
        "target_consumer_id": fc.target_consumer_id,
        "fraud_profile": fc.fraud_profile,
        "message": "Fraudulent consumer injected",
        "timestamp": _ts(),
    }


@router.post("/merchant/inject")
def inject_fraudulent_merchant(body: InjectMerchantRequest):
    try:
        fm = fraudster_agent.create_fraudulent_merchant(body.fraud_type, state)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {
        "fraudulent_merchant_id": fm.fraudulent_merchant_id,
        "merchant_name": fm.merchant_name,
        "fraud_type": fm.fraud_type,
        "mcc": fm.mcc,
        "message": "Fraudulent merchant injected",
        "timestamp": _ts(),
    }


@router.post("/consumer/attempt")
def fraud_attempt(body: FraudAttemptRequest):
    fc = state.fraudulent_consumers.get(body.fraudulent_consumer_id)
    if fc is None:
        raise HTTPException(
            status_code=404,
            detail=f"Fraudulent consumer {body.fraudulent_consumer_id!r} not found",
        )

    if not fc.is_active:
        raise HTTPException(
            status_code=400,
            detail=f"Fraudulent consumer {body.fraudulent_consumer_id!r} is not active",
        )

    amount = fraudster_agent.get_fraud_attempt_amount(fc.fraud_profile)
    now = datetime.utcnow().isoformat() + "Z"
    audit_trail: list[dict] = []

    # Step 1: Consumer — stolen token resolves to the real victim's account
    try:
        consumer = consumer_agent.validate_token(fc.payment_token, state)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    audit_trail.append({
        "agent": "consumer",
        "action": "token_validated",
        "timestamp": now,
        "consumer_id": consumer.consumer_id,
        "note": "fraud_attempt — stolen token",
    })

    # Step 2: Merchant
    try:
        merchant = merchant_agent.validate_merchant(body.merchant_id, state)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    audit_trail.append({
        "agent": "merchant",
        "action": "merchant_validated",
        "timestamp": now,
        "merchant_id": merchant.merchant_id,
    })

    # Step 3: Acquirer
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

    # Step 4: Network routing
    if state.network is None:
        raise HTTPException(status_code=503, detail="No network configured")
    issuer_id = network_agent.route_to_issuer(fc.payment_token, state)
    if not issuer_id:
        raise HTTPException(
            status_code=400,
            detail=f"No route to issuer for BIN {fc.payment_token[:6]!r}",
        )
    audit_trail.append({
        "agent": "network",
        "action": "routed_to_issuer",
        "timestamp": now,
        "bin_prefix": fc.payment_token[:6],
        "issuer_id": issuer_id,
    })

    # Fraud detection — runs against existing history before txn is stored
    fraud_assessment = fraud_detector.calculate_risk_score(
        fc.payment_token, amount, body.merchant_id, state
    )
    fraud_detected = fraud_assessment["recommendation"] == "decline"

    # Build transaction record
    transaction_id = f"TXN-{uuid4().hex[:8].upper()}"
    transaction = Transaction(
        transaction_id=transaction_id,
        consumer_id=consumer.consumer_id,
        merchant_id=merchant.merchant_id,
        acquirer_id=acquirer.acquirer_id,
        network_id=state.network.network_id,
        issuer_id=issuer_id,
        payment_token=fc.payment_token,
        amount=amount,
        currency="USD",
        mcc=merchant.mcc,
        status="pending",
        created_at=now,
        updated_at=now,
        audit_trail=audit_trail,
    )
    state.transactions[transaction_id] = transaction

    # Update fraud attempt counters (always, regardless of detection)
    fc.transactions_attempted += 1
    state.fraud_stats["total_fraud_attempts"] += 1

    if fraud_detected:
        transaction.status = "declined"
        transaction.decline_code = "05"
        transaction.decline_reason = "fraud_detection"
        transaction.updated_at = datetime.utcnow().isoformat() + "Z"
        state.fraud_stats["total_fraud_blocked"] += 1
        scoring_agent.award_points(
            "fraud_blocked", 100, "Fraud attempt correctly blocked by detection", state
        )
        adaptive_learning_agent.record_correct_decision(
            "fraud_blocked", fraud_assessment["risk_score"], fraud_assessment["signals"], state
        )
        return {
            "fraudulent_consumer_id": fc.fraudulent_consumer_id,
            "target_consumer_id": fc.target_consumer_id,
            "merchant_id": merchant.merchant_id,
            "amount": amount,
            "authorization_result": "declined",
            "auth_code": None,
            "fraud_detected": True,
            "risk_score": fraud_assessment["risk_score"],
            "signals": fraud_assessment["signals"],
            "message": "Fraud attempt blocked by detection",
            "score": state.score,
            "rank": scoring_agent.get_rank(state.score),
            "points_earned": 100,
            "timestamp": _ts(),
        }

    # Review queue path (medium-risk: 30 ≤ score < threshold)
    if fraud_assessment["recommendation"] == "review":
        transaction.status = "pending_review"
        review_id = f"REV-{uuid4().hex[:8].upper()}"
        review_item = ReviewQueueItem(
            review_id=review_id,
            transaction_id=transaction_id,
            payment_token=fc.payment_token,
            merchant_id=body.merchant_id,
            amount=amount,
            risk_score=fraud_assessment["risk_score"],
            signals=fraud_assessment["signals"],
            status="pending",
            queued_at=_ts(),
        )
        state.review_queue[review_id] = review_item
        return {
            "fraudulent_consumer_id": fc.fraudulent_consumer_id,
            "target_consumer_id": fc.target_consumer_id,
            "merchant_id": merchant.merchant_id,
            "amount": amount,
            "authorization_result": "pending_review",
            "review_id": review_id,
            "fraud_detected": False,
            "risk_score": fraud_assessment["risk_score"],
            "signals": fraud_assessment["signals"],
            "message": "Transaction flagged for manual review",
            "points_earned": 0,
            "timestamp": _ts(),
        }

    # Step 5: Issuer pipeline (fraud check passed)
    decision = issuer_agent.authorize(transaction_id, state)

    approved = decision["response_code"] == "00"
    if approved:
        transaction.status = "authorized"
        transaction.auth_code = decision["auth_code"]
        merchant_agent.add_authorized_transaction(
            merchant.merchant_id, transaction_id, amount, state
        )
        consumer_agent.record_purchase(consumer.consumer_id, transaction_id, state)
        network_agent.log_transaction(transaction_id, state)
    else:
        transaction.status = "declined"
        transaction.decline_code = decision["response_code"]
        transaction.decline_reason = decision.get("reason", decision["message"])

    transaction.updated_at = datetime.utcnow().isoformat() + "Z"

    if approved:
        fc.transactions_approved += 1
        state.fraud_stats["total_fraud_approved"] += 1
        state.fraud_stats["total_fraud_losses"] = round(
            state.fraud_stats["total_fraud_losses"] + amount, 2
        )
        fraud_detector.update_merchant_reputation(merchant.merchant_id, True, False, state)
        scoring_agent.award_points(
            "fraud_missed", -500,
            "Fraud attempt slipped through detection — transaction approved", state,
        )
        adaptive_learning_agent.record_incorrect_decision(
            "fraud_missed", fraud_assessment["risk_score"], fraud_assessment["signals"], state
        )
        pts = -500
    else:
        pts = 0

    return {
        "fraudulent_consumer_id": fc.fraudulent_consumer_id,
        "target_consumer_id": fc.target_consumer_id,
        "merchant_id": merchant.merchant_id,
        "amount": amount,
        "authorization_result": transaction.status,
        "auth_code": transaction.auth_code,
        "fraud_detected": False,
        "risk_score": fraud_assessment["risk_score"],
        "signals": fraud_assessment["signals"],
        "message": "Fraud attempt processed - not detected",
        "score": state.score,
        "rank": scoring_agent.get_rank(state.score),
        "points_earned": pts,
        "timestamp": _ts(),
    }


@router.get("/baseline/{payment_token}")
def get_consumer_baseline(payment_token: str):
    # Serve cached baseline if available; otherwise compute live from history.
    baseline = state.consumer_baselines.get(payment_token)
    if baseline is None:
        baseline = fraud_detector.build_consumer_baseline(payment_token, state)
    return {
        "payment_token": payment_token,
        "baseline": baseline,
        "timestamp": _ts(),
    }


@router.get("/stats")
def get_fraud_stats():
    attempts = state.fraud_stats["total_fraud_attempts"]
    blocked = state.fraud_stats["total_fraud_blocked"]
    false_positives = state.fraud_stats["total_false_positives"]

    detection_pct = round(blocked / attempts * 100) if attempts > 0 else 0
    fp_pct = round(false_positives / attempts * 100) if attempts > 0 else 0

    return {
        **state.fraud_stats,
        "detection_rate": f"{detection_pct}%",
        "false_positive_rate": f"{fp_pct}%",
    }


@router.get("/actors")
def get_fraud_actors():
    return {
        "fraudulent_consumers": [
            fc.model_dump() for fc in state.fraudulent_consumers.values()
        ],
        "fraudulent_merchants": [
            fm.model_dump() for fm in state.fraudulent_merchants.values()
        ],
        "total_fraudulent_consumers": len(state.fraudulent_consumers),
        "total_fraudulent_merchants": len(state.fraudulent_merchants),
    }


@router.post("/threshold")
def set_risk_threshold(body: ThresholdRequest):
    if body.threshold < 1 or body.threshold > 100:
        raise HTTPException(status_code=400, detail="threshold must be between 1 and 100")
    previous = state.risk_threshold
    state.risk_threshold = body.threshold
    state.threshold_manually_overridden = True
    if body.threshold < previous:
        effect = "More transactions will be blocked"
    elif body.threshold > previous:
        effect = "Fewer transactions will be blocked"
    else:
        effect = "Threshold unchanged"
    return {
        "previous_threshold": previous,
        "new_threshold": body.threshold,
        "effect": effect,
        "manual_override_active": True,
        "message": "Risk threshold updated — manual override active",
        "timestamp": _ts(),
    }


@router.get("/threshold")
def get_risk_threshold():
    t = state.risk_threshold
    return {
        "current_threshold": t,
        "description": f"Transactions scoring >= {t} are declined",
        "profile": _threshold_profile(t),
        "timestamp": _ts(),
    }


@router.get("/config")
def get_fraud_config():
    t = state.risk_threshold
    return {
        "risk_threshold": t,
        "profile": _threshold_profile(t),
        "check_weights": {
            "amount_anomaly": 30,
            "velocity_exceeded": 25,
            "new_merchant": 20,
            "high_risk_mcc": 25,
            "behavioral_deviation": 25,
            "mcc_deviation": 10,
        },
        "fraud_rate": state.fraud_stats["fraud_rate"],
        "timestamp": _ts(),
    }


@router.get("/review/queue")
def get_review_queue():
    items = list(state.review_queue.values())
    pending = [i for i in items if i.status == "pending"]
    approved = [i for i in items if i.status == "approved"]
    rejected = [i for i in items if i.status == "rejected"]
    return {
        "total_pending": len(pending),
        "total_approved": len(approved),
        "total_rejected": len(rejected),
        "queue": [
            {
                "review_id": item.review_id,
                "transaction_id": item.transaction_id,
                "amount": item.amount,
                "risk_score": item.risk_score,
                "signals": item.signals,
                "status": item.status,
                "queued_at": item.queued_at,
            }
            for item in items
        ],
    }


@router.post("/review/{review_id}/approve")
def approve_review_item(review_id: str):
    item = state.review_queue.get(review_id)
    if item is None:
        raise HTTPException(status_code=404, detail=f"Review item {review_id!r} not found")
    if item.status != "pending":
        raise HTTPException(
            status_code=400,
            detail=f"Review item is not pending (status: {item.status!r})",
        )

    now = datetime.utcnow().isoformat() + "Z"
    item.status = "approved"
    item.reviewed_at = now
    item.reviewer_decision = "approved"

    transaction = state.transactions.get(item.transaction_id)
    if transaction is None:
        raise HTTPException(status_code=500, detail="Transaction record missing from state")

    fraud_was_real = _is_fraud_token(item.payment_token)

    decision = issuer_agent.authorize(item.transaction_id, state)

    if decision["response_code"] == "00":
        transaction.status = "authorized"
        transaction.auth_code = decision["auth_code"]
        merchant_agent.add_authorized_transaction(
            item.merchant_id, item.transaction_id, item.amount, state
        )
        consumer_agent.record_purchase(transaction.consumer_id, item.transaction_id, state)
        network_agent.log_transaction(item.transaction_id, state)

        if fraud_was_real:
            points_earned = -500
            scoring_agent.award_points(
                "fraud_missed_in_review", -500,
                "Fraud approved during manual review", state,
            )
            adaptive_learning_agent.record_incorrect_decision(
                "fraud_missed_in_review", item.risk_score, item.signals, state
            )
            state.fraud_stats["total_fraud_approved"] += 1
            state.fraud_stats["total_fraud_losses"] = round(
                state.fraud_stats["total_fraud_losses"] + item.amount, 2
            )
            fraud_detector.update_merchant_reputation(item.merchant_id, True, False, state)
        else:
            points_earned = 25
            scoring_agent.award_points(
                "review_approved_correctly", 25,
                "Legitimate transaction correctly approved in review", state,
            )
            adaptive_learning_agent.record_correct_decision(
                "review_approved_correctly", item.risk_score, item.signals, state
            )
    else:
        transaction.status = "declined"
        transaction.decline_code = decision["response_code"]
        transaction.decline_reason = decision.get("reason", decision["message"])
        points_earned = 0

    transaction.updated_at = datetime.utcnow().isoformat() + "Z"

    return {
        "review_id": review_id,
        "transaction_id": item.transaction_id,
        "reviewer_decision": "approved",
        "authorization_result": transaction.status,
        "auth_code": transaction.auth_code,
        "risk_score": item.risk_score,
        "signals": item.signals,
        "fraud_was_real": fraud_was_real,
        "points_earned": points_earned,
        "score": state.score,
        "rank": scoring_agent.get_rank(state.score),
        "message": decision["message"],
        "timestamp": _ts(),
    }


@router.post("/review/{review_id}/reject")
def reject_review_item(review_id: str):
    item = state.review_queue.get(review_id)
    if item is None:
        raise HTTPException(status_code=404, detail=f"Review item {review_id!r} not found")
    if item.status != "pending":
        raise HTTPException(
            status_code=400,
            detail=f"Review item is not pending (status: {item.status!r})",
        )

    now = datetime.utcnow().isoformat() + "Z"
    item.status = "rejected"
    item.reviewed_at = now
    item.reviewer_decision = "rejected"

    transaction = state.transactions.get(item.transaction_id)
    if transaction:
        transaction.status = "declined"
        transaction.decline_code = "05"
        transaction.decline_reason = "manual_review_rejected"
        transaction.updated_at = now

    fraud_was_real = _is_fraud_token(item.payment_token)

    if fraud_was_real:
        points_earned = 100
        scoring_agent.award_points(
            "fraud_caught_in_review", 100,
            "Fraud correctly rejected during manual review", state,
        )
        adaptive_learning_agent.record_correct_decision(
            "fraud_caught_in_review", item.risk_score, item.signals, state
        )
        state.fraud_stats["total_fraud_blocked"] += 1
        message = "Transaction rejected — fraud confirmed"
    else:
        points_earned = -50
        scoring_agent.award_points(
            "false_positive_in_review", -50,
            "Legitimate transaction incorrectly rejected in review", state,
        )
        adaptive_learning_agent.record_incorrect_decision(
            "false_positive_in_review", item.risk_score, item.signals, state
        )
        state.fraud_stats["total_false_positives"] += 1
        message = "Transaction rejected — legitimate transaction blocked"

    return {
        "review_id": review_id,
        "transaction_id": item.transaction_id,
        "reviewer_decision": "rejected",
        "fraud_was_real": fraud_was_real,
        "points_earned": points_earned,
        "score": state.score,
        "rank": scoring_agent.get_rank(state.score),
        "message": message,
        "timestamp": _ts(),
    }


@router.get("/issuer/profiles")
def get_issuer_profiles():
    return {
        "active_profile": state.active_issuer_profile,
        "profiles": ISSUER_PROFILES,
    }


@router.post("/issuer/profile")
def set_issuer_profile(body: IssuerProfileRequest):
    if body.profile_name not in ISSUER_PROFILES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid profile {body.profile_name!r}. Must be one of: conservative, balanced, aggressive",
        )
    previous = state.active_issuer_profile
    profile_data = ISSUER_PROFILES[body.profile_name]
    state.active_issuer_profile = body.profile_name
    state.risk_threshold = profile_data["risk_threshold"]
    state.threshold_manually_overridden = False
    return {
        "previous_profile": previous,
        "new_profile": body.profile_name,
        "new_threshold": profile_data["risk_threshold"],
        "description": profile_data["description"],
        "message": "Issuer risk profile updated",
        "timestamp": _ts(),
    }


@router.get("/issuer/profile")
def get_issuer_profile():
    profile_data = ISSUER_PROFILES.get(state.active_issuer_profile, ISSUER_PROFILES["balanced"])
    effective_threshold = fraud_detector.get_risk_threshold(state)
    return {
        "active_profile": state.active_issuer_profile,
        "risk_threshold": effective_threshold,
        "manually_overridden": state.threshold_manually_overridden,
        "description": profile_data["description"],
        "false_positive_tolerance": profile_data["false_positive_tolerance"],
        "fraud_tolerance": profile_data["fraud_tolerance"],
        "timestamp": _ts(),
    }


@router.post("/learning/enable")
def enable_adaptive_learning():
    state.adaptive_learning.enabled = True
    return {
        "enabled": True,
        "message": "Adaptive learning enabled",
        "timestamp": _ts(),
    }


@router.post("/learning/disable")
def disable_adaptive_learning():
    state.adaptive_learning.enabled = False
    return {
        "enabled": False,
        "message": "Adaptive learning disabled",
        "timestamp": _ts(),
    }


@router.get("/learning/summary")
def get_adaptive_learning_summary():
    return adaptive_learning_agent.get_learning_summary(state)


@router.get("/learning/log")
def get_learning_log():
    al = state.adaptive_learning
    return {
        "enabled": al.enabled,
        "total_entries": len(al.learning_log),
        "log": al.learning_log,
    }


@router.get("/merchant/reputation/{merchant_id}")
def get_merchant_reputation(merchant_id: str):
    rep = state.merchant_reputations.get(merchant_id)
    if rep is None:
        raise HTTPException(status_code=404, detail=f"No reputation record for {merchant_id!r}")
    return {
        "merchant_id": rep.merchant_id,
        "reputation_score": rep.reputation_score,
        "risk_category": rep.risk_category,
        "fraud_rate": f"{round(rep.fraud_rate * 100, 2)}%",
        "chargeback_rate": f"{round(rep.chargeback_rate * 100, 2)}%",
        "total_transactions": rep.total_transactions,
        "total_fraud_transactions": rep.total_fraud_transactions,
        "total_chargebacks": rep.total_chargebacks,
        "days_on_network": rep.days_on_network,
        "timestamp": _ts(),
    }


@router.get("/merchant/reputations")
def get_all_merchant_reputations():
    reps = list(state.merchant_reputations.values())
    high_risk = [r for r in reps if r.risk_category == "high_risk"]
    elevated = [r for r in reps if r.risk_category == "elevated"]
    trusted = [r for r in reps if r.risk_category == "trusted"]
    return {
        "total_merchants": len(reps),
        "merchants": [r.model_dump() for r in reps],
        "high_risk_count": len(high_risk),
        "elevated_count": len(elevated),
        "trusted_count": len(trusted),
    }
