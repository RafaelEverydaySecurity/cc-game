from datetime import datetime
from models.agents import (
    BillingAddress,
    Consumer,
    Merchant,
    MDR,
    Acquirer,
    AssessmentFee,
    Network,
    ConsumerAccount,
    Issuer,
    FraudulentConsumer,
    FraudulentMerchant,
    MerchantReputation,
    AdaptiveLearningState,
)
from models.transaction import Transaction, Dispute, ReviewQueueItem


ISSUER_PROFILES = {
    "conservative": {
        "profile_name": "conservative",
        "risk_threshold": 40,
        "description": "Block anything suspicious. High false positive rate but catches more fraud.",
        "false_positive_tolerance": "low",
        "fraud_tolerance": "low",
    },
    "balanced": {
        "profile_name": "balanced",
        "risk_threshold": 60,
        "description": "Balance between fraud prevention and customer experience.",
        "false_positive_tolerance": "medium",
        "fraud_tolerance": "medium",
    },
    "aggressive": {
        "profile_name": "aggressive",
        "risk_threshold": 80,
        "description": "Approve more transactions. Prioritize customer experience over fraud prevention.",
        "false_positive_tolerance": "high",
        "fraud_tolerance": "high",
    },
}


class GameState:
    def __init__(self):
        self.consumers: dict[str, Consumer] = {}
        self.merchants: dict[str, Merchant] = {}
        self.acquirer: Acquirer | None = None
        self.network: Network | None = None
        self.issuer: Issuer | None = None
        self.transactions: dict[str, Transaction] = {}
        self.disputes: dict[str, Dispute] = {}
        self.score: int = 0
        self.score_history: list[dict] = []
        self.event_log: list[dict] = []
        self.leaderboard: list[dict] = []
        self.network_health: dict = {"status": "healthy", "congestion_level": 0}
        self.risk_threshold: int = 60
        self.consumer_baselines: dict = {}
        self.review_queue: dict[str, ReviewQueueItem] = {}
        self.fraudulent_consumers: dict[str, FraudulentConsumer] = {}
        self.fraudulent_merchants: dict[str, FraudulentMerchant] = {}
        self.merchant_reputations: dict[str, MerchantReputation] = {}
        self.active_issuer_profile: str = "balanced"
        self.threshold_manually_overridden: bool = False
        self.adaptive_learning: AdaptiveLearningState = AdaptiveLearningState()
        self.fraud_stats: dict = {
            "total_fraud_attempts": 0,
            "total_fraud_approved": 0,
            "total_fraud_blocked": 0,
            "total_fraud_losses": 0.0,
            "total_false_positives": 0,
            "fraud_rate": 0.05,
        }


state = GameState()


def seed() -> None:
    # ── Consumers ────────────────────────────────────────────────────────────
    # Two cardholders with distinct credit limits.
    # Payment tokens use 16-digit PAN format; BIN prefix routes to ISS-001.
    state.consumers = {
        "CON-001": Consumer(
            consumer_id="CON-001",
            name="Jane Doe",
            payment_token="4111110000001001",
            billing_address=BillingAddress(
                street="123 Main St",
                city="Austin",
                state="TX",
                zip="78701",
                country="US",
            ),
            credit_limit=5000.00,
            available_credit=5000.00,
            account_status="active",
            purchase_history=[],
        ),
        "CON-002": Consumer(
            consumer_id="CON-002",
            name="Bob Smith",
            payment_token="4222220000001002",
            billing_address=BillingAddress(
                street="456 Oak Ave",
                city="Austin",
                state="TX",
                zip="78702",
                country="US",
            ),
            credit_limit=2500.00,
            available_credit=2500.00,
            account_status="active",
            purchase_history=[],
        ),
    }

    # ── Merchants ─────────────────────────────────────────────────────────────
    # Two merchants across different MCC categories to demonstrate
    # per-MCC interchange rate differences during clearing.
    state.merchants = {
        "MID-001": Merchant(
            merchant_id="MID-001",
            merchant_name="Acme Electronics",
            mcc="5734",        # Computer/electronics stores
            terminal_id="TID-001",
            descriptor="ACME ELECTRONICS",
            entry_mode="chip",
            channel="card_present",
            chargeback_ratio=0.002,
        ),
        "MID-002": Merchant(
            merchant_id="MID-002",
            merchant_name="Java Junction Coffee",
            mcc="5812",        # Eating places/restaurants
            terminal_id="TID-002",
            descriptor="JAVA JUNCTION",
            entry_mode="contactless",
            channel="card_present",
            chargeback_ratio=0.001,
        ),
        # High-risk MCC merchant used by fraud detection tests and the game loop's
        # fraud scenarios.  MCC 7995 = Betting/Wagering establishments.
        "MID-003": Merchant(
            merchant_id="MID-003",
            merchant_name="Lucky Strike Casino",
            mcc="7995",
            terminal_id="TID-003",
            descriptor="LUCKY STRIKE CASINO",
            entry_mode="keyed",
            channel="ecom",
            chargeback_ratio=0.003,
        ),
    }

    # ── Acquirer ──────────────────────────────────────────────────────────────
    # Single acquiring bank sponsoring both merchants.
    # MDR is interchange-plus pricing: 2.8% + $0.10 flat per transaction.
    state.acquirer = Acquirer(
        acquirer_id="ACQ-001",
        name="First Commerce Bank",
        merchant_accounts=["MID-001", "MID-002", "MID-003"],
        mdr=MDR(
            rate_pct=0.028,   # 2.8% total (interchange + assessment + markup)
            fixed_fee=0.10,   # $0.10 per transaction
            model="interchange_plus",
        ),
        settlement_records=[],
    )

    # ── Network ───────────────────────────────────────────────────────────────
    # Visa network with a BIN routing table and per-MCC interchange rates.
    # Assessment fee is 0.14% + $0.0195 per transaction (Visa standard).
    state.network = Network(
        network_id="NET-VISA",
        name="Visa",
        # Maps the first 6 digits of a payment token to the responsible issuer.
        routing_table={
            "411111": "ISS-001",
            "422222": "ISS-001",
        },
        # Interchange rates by MCC. "default" is the fallback for unmapped codes.
        interchange_rules={
            "5734": 0.021,   # Computer/electronics stores — 2.1%
            "5812": 0.019,   # Eating places/restaurants — 1.9%
            "default": 0.020,
        },
        assessment_fee=AssessmentFee(
            rate_pct=0.0014,   # 0.14% of transaction amount
            fixed_fee=0.0195,  # $0.0195 per transaction
        ),
        transaction_ledger=[],
    )

    # ── Issuer ────────────────────────────────────────────────────────────────
    # Single issuing bank (Capital Trust) that holds accounts for both consumers.
    # Consumer accounts mirror the consumer credit limits set above.
    state.issuer = Issuer(
        issuer_id="ISS-001",
        name="Capital Trust Bank",
        consumer_accounts={
            "CON-001": ConsumerAccount(
                consumer_id="CON-001",
                card_token="4111110000001001",
                card_status="active",
                card_expiry="2028-09",
                credit_limit=5000.00,
                available_credit=5000.00,
                current_balance=0.00,
                velocity_72h=0,
            ),
            "CON-002": ConsumerAccount(
                consumer_id="CON-002",
                card_token="4222220000001002",
                card_status="active",
                card_expiry="2027-06",
                credit_limit=2500.00,
                available_credit=2500.00,
                current_balance=0.00,
                velocity_72h=0,
            ),
        },
        authorization_holds=[],
        posted_transactions=[],
    )

    # ── Volatile state reset ──────────────────────────────────────────────────
    # Everything below resets on /game/start and /game/reset.
    # The leaderboard is intentionally NOT reset — scores persist across games.
    state.transactions = {}
    state.disputes = {}
    state.score = 0
    state.score_history = []
    state.event_log = []
    state.network_health = {"status": "healthy", "congestion_level": 0}
    state.risk_threshold = 60
    state.consumer_baselines = {}
    state.review_queue = {}
    state.fraudulent_consumers = {}
    state.fraudulent_merchants = {}
    state.active_issuer_profile = "balanced"
    state.threshold_manually_overridden = False
    state.adaptive_learning = AdaptiveLearningState()
    state.fraud_stats = {
        "total_fraud_attempts": 0,
        "total_fraud_approved": 0,
        "total_fraud_blocked": 0,
        "total_fraud_losses": 0.0,
        "total_false_positives": 0,
        "fraud_rate": 0.05,
    }

    # ── Merchant reputations — seeded with historical standing ────────────────
    # MID-001 and MID-002 are established, trusted merchants (1 year on network).
    # MID-003 (casino, high-risk MCC) is newer and starts at elevated risk.
    _now = datetime.utcnow().isoformat() + "Z"
    state.merchant_reputations = {
        "MID-001": MerchantReputation(
            merchant_id="MID-001",
            reputation_score=100,
            risk_category="trusted",
            days_on_network=365,
            last_updated=_now,
        ),
        "MID-002": MerchantReputation(
            merchant_id="MID-002",
            reputation_score=100,
            risk_category="trusted",
            days_on_network=365,
            last_updated=_now,
        ),
        "MID-003": MerchantReputation(
            merchant_id="MID-003",
            reputation_score=50,
            risk_category="elevated",
            days_on_network=30,
            last_updated=_now,
        ),
    }


def reset() -> None:
    seed()
