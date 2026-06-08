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
)
from models.transaction import Transaction, Dispute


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
        self.fraudulent_consumers: dict[str, FraudulentConsumer] = {}
        self.fraudulent_merchants: dict[str, FraudulentMerchant] = {}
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
    state.fraudulent_consumers = {}
    state.fraudulent_merchants = {}
    state.fraud_stats = {
        "total_fraud_attempts": 0,
        "total_fraud_approved": 0,
        "total_fraud_blocked": 0,
        "total_fraud_losses": 0.0,
        "total_false_positives": 0,
        "fraud_rate": 0.05,
    }


def reset() -> None:
    seed()
