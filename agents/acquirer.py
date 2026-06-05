"""
Acquirer agent — pure functions, no state ownership.

Responsibilities:
- Validate that a merchant is registered and active under this acquirer
- Validate the acquirer itself is configured
- Provide BIN-based routing by reading the network routing table
- Calculate MDR fee breakdowns for settlement
"""


def validate_acquirer(acquirer_id: str, state):
    """
    Returns the Acquirer if acquirer_id matches the registered acquirer.
    Raises ValueError if the acquirer is not found or not configured.
    """
    if state.acquirer is None:
        raise ValueError("No acquirer configured")
    if state.acquirer.acquirer_id != acquirer_id:
        raise ValueError(f"Acquirer {acquirer_id!r} not found")
    return state.acquirer


def get_issuer_route(payment_token: str, state) -> str | None:
    """
    Reads the network routing table and returns the issuer_id for this
    payment token's BIN prefix (first 6 digits), or None if unroutable.
    """
    if state.network is None:
        return None
    bin_prefix = payment_token[:6]
    return state.network.routing_table.get(bin_prefix)


def get_bin_from_token(payment_token: str) -> str:
    """Extracts the 6-digit BIN (first 6 characters) from a payment token."""
    return payment_token[:6]


def fund_merchant(merchant_id: str, amount: float, state) -> None:
    """Credits a merchant's account_balance with the net settlement payout."""
    merchant = state.merchants.get(merchant_id)
    if merchant:
        merchant.account_balance = round(merchant.account_balance + amount, 2)


def calculate_mdr(amount: float, state) -> dict:
    """
    Returns a breakdown of MDR components for a given transaction amount.

    Example return:
        {
            "rate_pct": 0.028,
            "fixed_fee": 0.10,
            "total_fee": 2.62,
            "net_to_merchant": 81.37
        }
    """
    if state.acquirer is None:
        return {}
    mdr = state.acquirer.mdr
    total_fee = round(amount * mdr.rate_pct + mdr.fixed_fee, 4)
    return {
        "rate_pct": mdr.rate_pct,
        "fixed_fee": mdr.fixed_fee,
        "total_fee": total_fee,
        "net_to_merchant": round(amount - total_fee, 4),
    }
