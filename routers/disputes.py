from datetime import datetime
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, field_validator
from data.seed import state
import agents.dispute as dispute_agent
import agents.fraud_detector as fraud_detector
import agents.scoring as scoring_agent

router = APIRouter(prefix="/disputes", tags=["disputes"])


def _ts() -> str:
    return datetime.utcnow().isoformat() + "Z"


class OpenDisputeRequest(BaseModel):
    reason: str

    @field_validator("reason")
    @classmethod
    def reason_must_be_sufficient(cls, v):
        if not v.strip():
            raise ValueError("reason must not be empty")
        if len(v.strip()) < 10:
            raise ValueError("reason must be at least 10 characters")
        return v


class MerchantRespondRequest(BaseModel):
    response: str
    accept: bool

    @field_validator("response")
    @classmethod
    def response_must_not_be_empty(cls, v):
        if not v.strip():
            raise ValueError("response must not be empty")
        return v


class AdjudicateRequest(BaseModel):
    found_for_consumer: bool


@router.post("/{dispute_id}/respond")
def merchant_respond(dispute_id: str, body: MerchantRespondRequest):
    score_before = state.score
    try:
        dispute = dispute_agent.merchant_respond(
            dispute_id, body.response, body.accept, state
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if dispute.chargeback_issued:
        fraud_detector.update_merchant_reputation(dispute.merchant_id, False, True, state)

    points_earned = state.score - score_before
    return {
        **dispute.model_dump(),
        "score": state.score,
        "rank": scoring_agent.get_rank(state.score),
        "points_earned": points_earned,
        "message": "Merchant accepted chargeback" if body.accept else "Merchant contested dispute",
        "timestamp": _ts(),
    }


@router.post("/{dispute_id}/adjudicate")
def adjudicate_dispute(dispute_id: str, body: AdjudicateRequest):
    score_before = state.score
    try:
        dispute = dispute_agent.adjudicate(dispute_id, body.found_for_consumer, state)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if dispute.chargeback_issued:
        fraud_detector.update_merchant_reputation(dispute.merchant_id, False, True, state)

    points_earned = state.score - score_before
    if body.found_for_consumer:
        message = "Dispute resolved for consumer. Chargeback issued."
    else:
        message = "Dispute resolved for merchant. Provisional credit reversed."
    return {
        **dispute.model_dump(),
        "score": state.score,
        "rank": scoring_agent.get_rank(state.score),
        "points_earned": points_earned,
        "message": message,
        "timestamp": _ts(),
    }


@router.post("/{transaction_id}")
def open_dispute(transaction_id: str, body: OpenDisputeRequest):
    score_before = state.score
    try:
        dispute = dispute_agent.open_dispute(transaction_id, body.reason, state)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    points_earned = state.score - score_before
    return {
        **dispute.model_dump(),
        "provisional_credit": dispute.amount,
        "score": state.score,
        "rank": scoring_agent.get_rank(state.score),
        "points_earned": points_earned,
        "message": "Dispute opened. Provisional credit issued.",
        "timestamp": _ts(),
    }


@router.get("")
def list_disputes():
    disputes = list(state.disputes.values())
    open_count = sum(1 for d in disputes if d.status == "open")
    resolved_statuses = {"merchant_accepted", "resolved_consumer", "resolved_merchant"}
    resolved_count = sum(1 for d in disputes if d.status in resolved_statuses)

    total_settled = sum(1 for t in state.transactions.values() if t.status == "settled")
    chargebacks = sum(1 for d in disputes if d.chargeback_issued)
    chargeback_rate = (
        f"{round(chargebacks / total_settled * 100, 2)}%"
        if total_settled > 0 else "0.0%"
    )

    return {
        "total_disputes": len(disputes),
        "open": open_count,
        "resolved": resolved_count,
        "chargeback_rate": chargeback_rate,
        "disputes": [d.model_dump() for d in disputes],
        "score": state.score,
        "rank": scoring_agent.get_rank(state.score),
        "message": "Dispute list",
        "timestamp": _ts(),
    }


@router.get("/{dispute_id}")
def get_dispute(dispute_id: str):
    dispute = state.disputes.get(dispute_id)
    if dispute is None:
        raise HTTPException(status_code=404, detail=f"Dispute {dispute_id!r} not found")
    return {
        **dispute.model_dump(),
        "score": state.score,
        "rank": scoring_agent.get_rank(state.score),
        "message": "Dispute details",
        "timestamp": _ts(),
    }
