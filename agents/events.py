"""
Events agent — pure functions, no state ownership.

Fires random game events at each lifecycle phase.
Each check function rolls once and returns at most one event,
or None. Scoring and event_log writes happen inside each function;
the router is responsible for transaction-level side effects.
"""
import random
from datetime import datetime
import agents.scoring as scoring_agent


def _log(event_obj: dict, state) -> None:
    state.event_log.append({
        **event_obj,
        "timestamp": datetime.utcnow().isoformat() + "Z",
    })


# ── Consumer Events (fire on authorization) ───────────────────────────────────

def check_consumer_events(state) -> dict | None:
    """5% big_spender, 4% suspicious_activity, 3% loyal_customer."""
    r = random.random()
    if r < 0.05:
        event = {"event": "big_spender", "message": "Big spender detected", "points": 5}
        scoring_agent.award_points("event_big_spender", 5, "Big spender detected", state)
        _log(event, state)
        return event
    if r < 0.09:
        event = {"event": "suspicious_activity", "message": "Suspicious activity detected", "points": -5}
        scoring_agent.award_points("event_suspicious_activity", -5, "Suspicious activity detected", state)
        _log(event, state)
        return event
    if r < 0.12:
        event = {"event": "loyal_customer", "message": "Loyal customer recognized", "points": 3}
        scoring_agent.award_points("event_loyal_customer", 3, "Loyal customer recognized", state)
        _log(event, state)
        return event
    return None


# ── Merchant Events (fire on capture) ─────────────────────────────────────────

def check_merchant_events(state) -> dict | None:
    """5% high_volume_day, 4% chargeback_threat, 3% terminal_error."""
    r = random.random()
    if r < 0.05:
        event = {"event": "high_volume_day", "message": "High volume day at merchant", "points": 2}
        scoring_agent.award_points("event_high_volume_day", 2, "High volume day at merchant", state)
        _log(event, state)
        return event
    if r < 0.09:
        event = {"event": "chargeback_threat", "message": "Chargeback threat detected", "points": -3}
        scoring_agent.award_points("event_chargeback_threat", -3, "Chargeback threat detected", state)
        _log(event, state)
        return event
    if r < 0.12:
        event = {"event": "terminal_error", "message": "Terminal error — please retry", "points": -1}
        scoring_agent.award_points("event_terminal_error", -1, "Terminal error — please retry", state)
        _log(event, state)
        return event
    return None


# ── Network Events (fire on batch/clear) ──────────────────────────────────────

def check_network_events(state) -> dict | None:
    """5% network_congestion, 3% interchange_spike, 2% smooth_processing."""
    r = random.random()
    if r < 0.05:
        event = {"event": "network_congestion", "message": "Network congestion detected", "points": -5}
        scoring_agent.award_points("event_network_congestion", -5, "Network congestion detected", state)
        _log(event, state)
        return event
    if r < 0.08:
        event = {"event": "interchange_spike", "message": "Interchange spike event", "points": 0}
        _log(event, state)
        return event
    if r < 0.10:
        event = {"event": "smooth_processing", "message": "Smooth processing bonus", "points": 10}
        scoring_agent.award_points("event_smooth_processing", 10, "Smooth processing bonus", state)
        _log(event, state)
        return event
    return None


# ── Issuer Events (fire on settlement) ────────────────────────────────────────

def check_issuer_events(state) -> dict | None:
    """4% fraud_sweep, 5% fast_settlement, 3% liquidity_crunch."""
    r = random.random()
    if r < 0.04:
        event = {"event": "fraud_sweep", "message": "Fraud sweep — transaction flagged for review", "points": -10}
        scoring_agent.award_points("event_fraud_sweep", -10, "Fraud sweep — transaction flagged for review", state)
        _log(event, state)
        return event
    if r < 0.09:
        event = {"event": "fast_settlement", "message": "Fast settlement bonus", "points": 15}
        scoring_agent.award_points("event_fast_settlement", 15, "Fast settlement bonus", state)
        _log(event, state)
        return event
    if r < 0.12:
        event = {"event": "liquidity_crunch", "message": "Issuer liquidity issue — settlement pending", "points": -5}
        scoring_agent.award_points("event_liquidity_crunch", -5, "Issuer liquidity issue — settlement pending", state)
        _log(event, state)
        return event
    return None
