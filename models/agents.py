from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class BillingAddress(BaseModel):
    street: str
    city: str
    state: str
    zip: str
    country: str


class Consumer(BaseModel):
    consumer_id: str
    name: str
    payment_token: str
    billing_address: BillingAddress
    credit_limit: float
    available_credit: float
    account_status: str  # active | blocked | closed
    purchase_history: list[str] = []


class Merchant(BaseModel):
    merchant_id: str
    merchant_name: str
    mcc: str
    terminal_id: str
    descriptor: str
    entry_mode: str   # chip | contactless | swipe | keyed | ecom_token
    channel: str      # card_present | ecom | moto
    batch_id: Optional[str] = None
    authorized_transactions: list[str] = []
    chargeback_ratio: float = 0.0
    account_balance: float = 0.0
    batch_summary: dict = Field(default_factory=lambda: {
        "total_authorized": 0.0,
        "total_captured": 0.0,
        "total_settled": 0.0,
        "transaction_count": 0,
    })


class MDR(BaseModel):
    rate_pct: float   # e.g. 0.028 = 2.8%
    fixed_fee: float  # per-transaction fixed component in USD
    model: str        # interchange_plus | flat_rate | tiered


class Acquirer(BaseModel):
    acquirer_id: str
    name: str
    merchant_accounts: list[str] = []  # list of merchant_ids
    mdr: MDR
    settlement_records: list[dict] = []


class AssessmentFee(BaseModel):
    rate_pct: float   # e.g. 0.0014 = 0.14%
    fixed_fee: float  # per-transaction fixed component in USD


class Network(BaseModel):
    network_id: str
    name: str
    routing_table: dict[str, str] = {}    # BIN prefix (6-8 digits) -> issuer_id
    interchange_rules: dict[str, float] = {}  # MCC -> rate (e.g. "5734" -> 0.021)
    assessment_fee: AssessmentFee
    transaction_ledger: list[dict] = []


class ConsumerAccount(BaseModel):
    consumer_id: str
    card_token: str
    card_status: str   # active | blocked | expired | lost | stolen
    card_expiry: str   # YYYY-MM
    credit_limit: float
    available_credit: float
    current_balance: float
    velocity_72h: int = 0  # transactions in the last 72 hours
    fraud_score: float = 0.0  # 0.0–1.0; scores above 0.85 are declined


class Issuer(BaseModel):
    issuer_id: str
    name: str
    consumer_accounts: dict[str, ConsumerAccount] = {}  # consumer_id -> account
    authorization_holds: list[dict] = []
    posted_transactions: list[dict] = []


class FraudulentConsumer(BaseModel):
    fraudulent_consumer_id: str
    name: str
    payment_token: str           # stolen from a real consumer
    target_consumer_id: str      # victim consumer_id
    fraud_profile: str           # high_velocity | large_amounts | mcc_mismatch
    transactions_attempted: int = 0
    transactions_approved: int = 0
    is_active: bool = True
    created_at: str


class FraudulentMerchant(BaseModel):
    fraudulent_merchant_id: str
    merchant_name: str
    mcc: str
    fraud_type: str              # transaction_splitting | fake_transactions | collusion
    total_fake_volume: float = 0.0
    chargeback_count: int = 0
    is_active: bool = True
    created_at: str


class MerchantReputation(BaseModel):
    merchant_id: str
    total_transactions: int = 0
    total_fraud_transactions: int = 0
    total_chargebacks: int = 0
    fraud_rate: float = 0.0
    chargeback_rate: float = 0.0
    reputation_score: int = 100
    risk_category: str = "standard"   # trusted | standard | elevated | high_risk
    days_on_network: int = 0
    last_updated: str = Field(
        default_factory=lambda: datetime.utcnow().isoformat() + "Z"
    )


class IssuerRiskProfile(BaseModel):
    profile_name: str   # conservative | balanced | aggressive
    risk_threshold: int
    description: str
    false_positive_tolerance: str   # low | medium | high
    fraud_tolerance: str            # low | medium | high


class AdaptiveLearningState(BaseModel):
    enabled: bool = False
    total_correct_decisions: int = 0
    total_incorrect_decisions: int = 0
    accuracy_rate: float = 0.0
    threshold_adjustments: int = 0
    last_adjustment: Optional[str] = None
    learning_log: list[dict] = Field(default_factory=list)
