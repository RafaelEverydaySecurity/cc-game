"""
Game loop agent — orchestrates a full payment lifecycle per round.
Pure async function; accepts state as a parameter.
"""
import asyncio
import random
from uuid import uuid4
from datetime import datetime

import agents.consumer as consumer_agent
import agents.merchant as merchant_agent
import agents.network as network_agent
import agents.issuer as issuer_agent
import agents.acquirer as acquirer_agent
import agents.scoring as scoring_agent
import agents.events as events_agent
from models.transaction import Transaction


async def run_loop(rounds: int, speed: str, state) -> dict:
    """
    Runs authorize → capture → clear → settle for each round.
    Fires events at each lifecycle stage. Stops early if score drops below -50.
    """
    results = []
    game_over = False
    game_over_reason = None
    score_at_start = state.score

    consumers = list(state.consumers.values())
    merchants = list(state.merchants.values())

    for round_num in range(1, rounds + 1):
        score_before_round = state.score
        last_event = None

        # ── Pick participants and amount ───────────────────────────────────────
        consumer = random.choice(consumers)
        merchant = random.choice(merchants)
        amount = round(random.uniform(5.0, 500.0), 2)

        now = datetime.utcnow().isoformat() + "Z"
        audit_trail = [
            {"agent": "consumer", "action": "token_validated",
             "timestamp": now, "consumer_id": consumer.consumer_id},
            {"agent": "merchant", "action": "merchant_validated",
             "timestamp": now, "merchant_id": merchant.merchant_id, "mcc": merchant.mcc},
            {"agent": "acquirer", "action": "acquirer_validated",
             "timestamp": now, "acquirer_id": state.acquirer.acquirer_id},
        ]
        issuer_id = network_agent.route_to_issuer(consumer.payment_token, state)
        audit_trail.append({
            "agent": "network", "action": "routed_to_issuer",
            "timestamp": now, "bin_prefix": consumer.payment_token[:6], "issuer_id": issuer_id,
        })

        # ── Build transaction record ───────────────────────────────────────────
        transaction_id = f"TXN-{uuid4().hex[:8].upper()}"
        txn = Transaction(
            transaction_id=transaction_id,
            consumer_id=consumer.consumer_id,
            merchant_id=merchant.merchant_id,
            acquirer_id=state.acquirer.acquirer_id,
            network_id=state.network.network_id,
            issuer_id=issuer_id,
            payment_token=consumer.payment_token,
            amount=amount,
            currency="USD",
            mcc=merchant.mcc,
            status="pending",
            created_at=now,
            updated_at=now,
            audit_trail=audit_trail,
        )
        state.transactions[transaction_id] = txn

        # ── Consumer events ────────────────────────────────────────────────────
        consumer_event = events_agent.check_consumer_events(state)
        if consumer_event:
            last_event = consumer_event
            now_e = datetime.utcnow().isoformat() + "Z"
            if consumer_event["event"] == "suspicious_activity":
                txn.status = "declined"
                txn.decline_code = "05"
                txn.decline_reason = consumer_event["message"]
                txn.updated_at = now_e
                txn.audit_trail.append({
                    "agent": "events", "action": "consumer_event",
                    "event": consumer_event["event"],
                    "message": consumer_event["message"],
                    "points": consumer_event["points"],
                    "timestamp": now_e,
                })
                # Congestion increments for suspicious_activity too (it's still an auth attempt)
                congestion = network_agent.update_congestion(state)
                if congestion["penalty_points"] != 0:
                    scoring_agent.award_points(
                        "network_congestion_penalty", congestion["penalty_points"],
                        f"Network {congestion['status']}: congestion penalty", state,
                    )
                results.append(_round_result(
                    round_num, consumer, merchant, txn.amount,
                    "declined", last_event, score_before_round, state,
                ))
                if state.score < -50:
                    game_over = True
                    game_over_reason = "Score dropped below -50"
                    break
                if speed == "slow":
                    await asyncio.sleep(0.5)
                continue
            if consumer_event["event"] == "big_spender":
                new_amount = round(amount * 1.5, 2)
                txn.audit_trail.append({
                    "agent": "events", "action": "consumer_event",
                    "event": consumer_event["event"],
                    "message": consumer_event["message"],
                    "points": consumer_event["points"],
                    "original_amount": amount, "new_amount": new_amount,
                    "timestamp": now_e,
                })
                txn.amount = new_amount
            else:
                txn.audit_trail.append({
                    "agent": "events", "action": "consumer_event",
                    "event": consumer_event["event"],
                    "message": consumer_event["message"],
                    "points": consumer_event["points"],
                    "timestamp": now_e,
                })

        # ── Authorization ──────────────────────────────────────────────────────
        decision = issuer_agent.authorize(transaction_id, state)
        updated_now = datetime.utcnow().isoformat() + "Z"

        # Congestion update for every auth (approved or declined)
        congestion = network_agent.update_congestion(state)
        if congestion["penalty_points"] != 0:
            scoring_agent.award_points(
                "network_congestion_penalty", congestion["penalty_points"],
                f"Network {congestion['status']}: congestion penalty", state,
            )

        if decision["response_code"] != "00":
            txn.status = "declined"
            txn.decline_code = decision["response_code"]
            txn.decline_reason = decision.get("reason", decision["message"])
            txn.updated_at = updated_now
            if decision["response_code"] in ("05", "65"):
                scoring_agent.award_points(
                    "authorization_declined_fraud", -5,
                    f"Declined: {decision['message']}", state,
                )
            else:
                scoring_agent.award_points(
                    "authorization_declined", -2,
                    f"Declined: {decision['message']}", state,
                )
            results.append(_round_result(
                round_num, consumer, merchant, txn.amount,
                "declined", last_event, score_before_round, state,
            ))
            if state.score < -50:
                game_over = True
                game_over_reason = "Score dropped below -50"
                break
            if speed == "slow":
                await asyncio.sleep(0.5)
            continue

        txn.status = "authorized"
        txn.auth_code = decision["auth_code"]
        merchant_agent.add_authorized_transaction(merchant.merchant_id, transaction_id, txn.amount, state)
        consumer_agent.record_purchase(consumer.consumer_id, transaction_id, state)
        network_agent.log_transaction(transaction_id, state)
        scoring_agent.award_points("authorization_approved", 10, "Successful authorization", state)

        # ── Capture (retry up to 3x on terminal_error) ────────────────────────
        captured = False
        merchant_event = None
        for _ in range(3):
            merchant_agent.capture_transaction(merchant.merchant_id, transaction_id, txn.amount, state)
            txn.status = "captured"
            txn.updated_at = datetime.utcnow().isoformat() + "Z"

            merchant_event = events_agent.check_merchant_events(state)
            if merchant_event and merchant_event["event"] == "terminal_error":
                last_event = merchant_event
                now_e = datetime.utcnow().isoformat() + "Z"
                txn.status = "authorized"
                txn.updated_at = datetime.utcnow().isoformat() + "Z"
                txn.audit_trail.append({
                    "agent": "events", "action": "merchant_event",
                    "event": merchant_event["event"],
                    "message": merchant_event["message"],
                    "points": merchant_event["points"],
                    "timestamp": now_e,
                })
                merchant_event = None
                continue

            captured = True
            if merchant_event:
                last_event = merchant_event
                now_e = datetime.utcnow().isoformat() + "Z"
                if merchant_event["event"] == "chargeback_threat":
                    m_obj = state.merchants.get(merchant.merchant_id)
                    if m_obj:
                        m_obj.chargeback_ratio = round(m_obj.chargeback_ratio + 0.005, 4)
                txn.audit_trail.append({
                    "agent": "events", "action": "merchant_event",
                    "event": merchant_event["event"],
                    "message": merchant_event["message"],
                    "points": merchant_event["points"],
                    "timestamp": now_e,
                })
            break

        if not captured:
            # All 3 capture attempts failed — void the hold and treat as declined
            issuer_agent.release_hold(transaction_id, state)
            txn.status = "voided"
            txn.updated_at = datetime.utcnow().isoformat() + "Z"
            results.append(_round_result(
                round_num, consumer, merchant, txn.amount,
                "declined", last_event, score_before_round, state,
            ))
            if state.score < -50:
                game_over = True
                game_over_reason = "Score dropped below -50"
                break
            if speed == "slow":
                await asyncio.sleep(0.5)
            continue

        # Score the capture
        age_hours = (
            datetime.utcnow() - datetime.fromisoformat(txn.created_at.rstrip("Z"))
        ).total_seconds() / 3600
        if age_hours <= 24:
            scoring_agent.award_points("capture_24h", 5, "Capture within 24h of authorization", state)
        else:
            scoring_agent.award_points("capture_7d", 2, "Capture within 7-day window", state)

        # ── Clear (inline — single transaction) ───────────────────────────────
        interchange_fee = network_agent.calculate_interchange(txn.mcc, txn.amount, state)
        assessment_fee = network_agent.calculate_assessment(txn.amount, state)
        now_clear = datetime.utcnow().isoformat() + "Z"
        txn.audit_trail.append({
            "agent": "network", "action": "transaction_cleared",
            "timestamp": now_clear,
            "interchange_fee": interchange_fee, "assessment_fee": assessment_fee,
        })
        issuer_agent.post_transaction(txn.consumer_id, txn.transaction_id, txn.amount, state)
        txn.interchange_fee = interchange_fee
        txn.assessment_fee = assessment_fee
        txn.status = "cleared"
        txn.updated_at = datetime.utcnow().isoformat() + "Z"

        batch_id = f"BATCH-{uuid4().hex[:8].upper()}"
        scoring_agent.award_points(
            "batch_clear", 15,
            f"Cleared 1 transaction(s) — batch {batch_id}", state,
        )

        # ── Network events ─────────────────────────────────────────────────────
        network_event = events_agent.check_network_events(state)
        if network_event:
            last_event = network_event
            now_e = datetime.utcnow().isoformat() + "Z"
            if network_event["event"] == "interchange_spike":
                txn.interchange_fee = round((txn.interchange_fee or 0.0) * 2, 4)
            elif network_event["event"] == "smooth_processing":
                txn.interchange_fee = 0.0
                txn.assessment_fee = 0.0
            txn.audit_trail.append({
                "agent": "events", "action": "network_event",
                "event": network_event["event"],
                "message": network_event["message"],
                "points": network_event["points"],
                "timestamp": now_e,
            })

        # ── Settle (inline — single transaction) ──────────────────────────────
        mdr = state.acquirer.mdr
        mdr_fee = round(txn.amount * mdr.rate_pct + mdr.fixed_fee, 4)
        merchant_payout = round(txn.amount - mdr_fee, 4)
        now_settle = datetime.utcnow().isoformat() + "Z"
        settlement_id = f"SET-{uuid4().hex[:8].upper()}"

        acquirer_agent.fund_merchant(txn.merchant_id, merchant_payout, state)
        merchant_agent.record_settlement(txn.merchant_id, txn.amount, state)
        txn.audit_trail.append({
            "agent": "acquirer", "action": "merchant_funded",
            "timestamp": now_settle,
            "merchant_id": txn.merchant_id,
            "mdr_fee": mdr_fee, "merchant_payout": merchant_payout,
        })
        txn.audit_trail.append({
            "agent": "network", "action": "settlement_complete",
            "timestamp": now_settle, "settlement_id": settlement_id,
        })
        txn.mdr_fee = mdr_fee
        txn.merchant_payout = merchant_payout
        txn.status = "settled"
        txn.updated_at = now_settle

        scoring_agent.award_points(
            "settlement", 20,
            f"Settled 1 transaction(s) — {settlement_id}", state,
        )
        network_agent.reset_congestion(state)

        # ── Issuer events ──────────────────────────────────────────────────────
        issuer_event = events_agent.check_issuer_events(state)
        if issuer_event:
            last_event = issuer_event
            now_e = datetime.utcnow().isoformat() + "Z"
            txn.audit_trail.append({
                "agent": "events", "action": "issuer_event",
                "event": issuer_event["event"],
                "message": issuer_event["message"],
                "points": issuer_event["points"],
                "timestamp": now_e,
            })

        results.append(_round_result(
            round_num, consumer, merchant, txn.amount,
            "settled", last_event, score_before_round, state,
        ))

        if state.score < -50:
            game_over = True
            game_over_reason = "Score dropped below -50"
            break

        if speed == "slow":
            await asyncio.sleep(0.5)

    return {
        "rounds_completed": len(results),
        "rounds_requested": rounds,
        "total_score_change": state.score - score_at_start,
        "final_score": state.score,
        "final_rank": scoring_agent.get_rank(state.score),
        "game_over": game_over,
        "game_over_reason": game_over_reason,
        "round_results": results,
    }


def _round_result(round_num, consumer, merchant, amount, status, event, score_before, state):
    return {
        "round": round_num,
        "consumer": consumer.name,
        "merchant": merchant.merchant_name,
        "amount": amount,
        "status": status,
        "event": event,
        "score_change": state.score - score_before,
        "running_score": state.score,
    }
