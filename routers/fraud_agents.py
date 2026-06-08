from uuid import uuid4
from datetime import datetime
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from data.seed import state
from models.transaction import Transaction
import agents.consumer as consumer_agent
import agents.merchant as merchant_agent
import agents.acquirer as acquirer_agent
import agents.network as network_agent
import agents.issuer as issuer_agent
import agents.fraudster as fraudster_agent
import agents.fraud_detector as fraud_detector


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
