"""
Fraudster agent — pure functions, no state ownership.

Responsibilities:
- Create fraudulent consumers who steal real cardholders' tokens
- Create fraudulent merchants operating with suspicious MCCs
- Compute transaction amounts that match a given fraud profile
"""
import random
import string
from datetime import datetime

from models.agents import FraudulentConsumer, FraudulentMerchant


VALID_FRAUD_PROFILES = {"high_velocity", "large_amounts", "mcc_mismatch"}
VALID_FRAUD_TYPES = {"transaction_splitting", "fake_transactions", "collusion"}

_MCC_BY_FRAUD_TYPE = {
    "transaction_splitting": "7995",
    "fake_transactions": "5094",
    "collusion": "5944",
}

_AMOUNT_RANGES = {
    "high_velocity": (10.00, 50.00),
    "large_amounts": (800.00, 2000.00),
    "mcc_mismatch": (100.00, 500.00),
}

_MERCHANT_NAMES = {
    "transaction_splitting": "SplitPay Solutions",
    "fake_transactions": "Phantom Goods LLC",
    "collusion": "Shadow Retail Co",
}


def _now() -> str:
    return datetime.utcnow().isoformat() + "Z"


def _random_suffix(k: int = 5) -> str:
    return "".join(random.choices(string.ascii_uppercase + string.digits, k=k))


def create_fraudulent_consumer(fraud_profile: str, state) -> FraudulentConsumer:
    """
    Creates a FraudulentConsumer that steals a payment token from a real consumer.
    Raises ValueError if fraud_profile is not recognised or no consumers exist.
    """
    if fraud_profile not in VALID_FRAUD_PROFILES:
        raise ValueError(
            f"Invalid fraud_profile {fraud_profile!r}. "
            f"Must be one of: {sorted(VALID_FRAUD_PROFILES)}"
        )

    if not state.consumers:
        raise ValueError("No consumers in state — cannot select a victim")

    victim = random.choice(list(state.consumers.values()))

    fraudulent_consumer_id = f"FRAUD-CON-{_random_suffix()}"

    fc = FraudulentConsumer(
        fraudulent_consumer_id=fraudulent_consumer_id,
        name=f"Fraudster ({fraud_profile})",
        payment_token=victim.payment_token,
        target_consumer_id=victim.consumer_id,
        fraud_profile=fraud_profile,
        transactions_attempted=0,
        transactions_approved=0,
        is_active=True,
        created_at=_now(),
    )

    state.fraudulent_consumers[fraudulent_consumer_id] = fc
    return fc


def create_fraudulent_merchant(fraud_type: str, state) -> FraudulentMerchant:
    """
    Creates a FraudulentMerchant with an MCC chosen to match its fraud type.
    Raises ValueError if fraud_type is not recognised.
    """
    if fraud_type not in VALID_FRAUD_TYPES:
        raise ValueError(
            f"Invalid fraud_type {fraud_type!r}. "
            f"Must be one of: {sorted(VALID_FRAUD_TYPES)}"
        )

    fraudulent_merchant_id = f"FRAUD-MER-{_random_suffix()}"

    fm = FraudulentMerchant(
        fraudulent_merchant_id=fraudulent_merchant_id,
        merchant_name=_MERCHANT_NAMES[fraud_type],
        mcc=_MCC_BY_FRAUD_TYPE[fraud_type],
        fraud_type=fraud_type,
        total_fake_volume=0.0,
        chargeback_count=0,
        is_active=True,
        created_at=_now(),
    )

    state.fraudulent_merchants[fraudulent_merchant_id] = fm
    return fm


def get_fraud_attempt_amount(fraud_profile: str) -> float:
    """
    Returns a random transaction amount appropriate for the given fraud_profile.
    Raises ValueError if fraud_profile is not recognised.
    """
    if fraud_profile not in VALID_FRAUD_PROFILES:
        raise ValueError(
            f"Invalid fraud_profile {fraud_profile!r}. "
            f"Must be one of: {sorted(VALID_FRAUD_PROFILES)}"
        )

    low, high = _AMOUNT_RANGES[fraud_profile]
    return round(random.uniform(low, high), 2)
