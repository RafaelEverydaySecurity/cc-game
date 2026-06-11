from typing import List, Optional
from pydantic import BaseModel


class Dispute(BaseModel):
    dispute_id: str
    transaction_id: str
    consumer_id: str
    merchant_id: str
    amount: float
    reason: str
    status: str  # open | merchant_accepted | merchant_contested | resolved_consumer | resolved_merchant
    provisional_credit_issued: bool = False
    merchant_response: Optional[str] = None
    issuer_decision: Optional[str] = None
    chargeback_issued: bool = False
    created_at: str
    updated_at: str
    audit_trail: list[dict] = []


class ReviewQueueItem(BaseModel):
    review_id: str
    transaction_id: str
    payment_token: str
    merchant_id: str
    amount: float
    risk_score: int
    signals: List[str]
    status: str  # pending | approved | rejected
    queued_at: str
    reviewed_at: Optional[str] = None
    reviewer_decision: Optional[str] = None


class Transaction(BaseModel):
    transaction_id: str
    consumer_id: str
    merchant_id: str
    acquirer_id: str
    network_id: str
    issuer_id: str
    payment_token: str
    amount: float
    currency: str = "USD"
    mcc: str
    status: str  # authorized | declined | voided | captured | cleared | settled
    auth_code: Optional[str] = None
    decline_code: Optional[str] = None
    decline_reason: Optional[str] = None
    authorization_hold: Optional[float] = None
    interchange_fee: Optional[float] = None
    assessment_fee: Optional[float] = None
    mdr_fee: Optional[float] = None
    merchant_payout: Optional[float] = None
    created_at: str
    updated_at: str
    audit_trail: list[dict] = []
