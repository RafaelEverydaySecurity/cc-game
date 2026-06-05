from collections import Counter
from datetime import datetime
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from data.seed import state, reset
import agents.scoring as scoring_agent

router = APIRouter(prefix="/game", tags=["game"])


def _ts() -> str:
    return datetime.utcnow().isoformat() + "Z"


class SubmitRequest(BaseModel):
    player_name: str


@router.get("/state")
def game_state():
    """Full snapshot of all agents and in-flight transactions."""
    return {
        "meta": {
            "phase": 6,
            "score": state.score,
            "rank": scoring_agent.get_rank(state.score),
            "transaction_count": len(state.transactions),
            "dispute_count": len(state.disputes),
            "network_health": state.network_health,
        },
        "network_health": state.network_health,
        "consumers": {k: v.model_dump() for k, v in state.consumers.items()},
        "merchants": {k: v.model_dump() for k, v in state.merchants.items()},
        "acquirer": state.acquirer.model_dump() if state.acquirer else None,
        "network": state.network.model_dump() if state.network else None,
        "issuer": state.issuer.model_dump() if state.issuer else None,
        "transactions": {k: v.model_dump() for k, v in state.transactions.items()},
        "score": state.score,
        "rank": scoring_agent.get_rank(state.score),
        "message": "Game state snapshot",
        "timestamp": _ts(),
    }


@router.get("/score")
def game_score():
    """Current score, rank, history, and transaction stats."""
    total = len(state.transactions)
    approved = sum(1 for t in state.transactions.values() if t.auth_code is not None)
    declined = sum(1 for t in state.transactions.values() if t.status == "declined")
    settled = sum(1 for t in state.transactions.values() if t.status == "settled")
    voided = sum(1 for t in state.transactions.values() if t.status == "voided")
    approval_rate = f"{round(approved / total * 100)}%" if total > 0 else "0%"
    return {
        "score": state.score,
        "rank": scoring_agent.get_rank(state.score),
        "score_history": state.score_history,
        "stats": {
            "total_transactions": total,
            "approved": approved,
            "declined": declined,
            "settled": settled,
            "voided": voided,
            "approval_rate": approval_rate,
        },
        "message": "Current score and history",
        "timestamp": _ts(),
    }


@router.get("/state/consumers")
def game_state_consumers():
    """Consumer accounts with available credit and purchase counts."""
    return {
        consumer_id: {
            "consumer_id": c.consumer_id,
            "name": c.name,
            "account_status": c.account_status,
            "credit_limit": c.credit_limit,
            "available_credit": c.available_credit,
            "purchase_count": len(c.purchase_history),
        }
        for consumer_id, c in state.consumers.items()
    } | {
        "_meta": {
            "score": state.score,
            "rank": scoring_agent.get_rank(state.score),
            "message": "Consumer account summary",
            "timestamp": _ts(),
        }
    }


@router.get("/state/merchants")
def game_state_merchants():
    """Merchant accounts with chargeback ratios, batch status, and funded balance."""
    return {
        merchant_id: {
            "merchant_id": m.merchant_id,
            "merchant_name": m.merchant_name,
            "mcc": m.mcc,
            "channel": m.channel,
            "entry_mode": m.entry_mode,
            "chargeback_ratio": m.chargeback_ratio,
            "authorized_transaction_count": len(m.authorized_transactions),
            "batch_id": m.batch_id,
            "account_balance": m.account_balance,
            "batch_summary": m.batch_summary,
        }
        for merchant_id, m in state.merchants.items()
    } | {
        "_meta": {
            "score": state.score,
            "rank": scoring_agent.get_rank(state.score),
            "message": "Merchant account summary",
            "timestamp": _ts(),
        }
    }


@router.get("/state/issuer")
def game_state_issuer():
    """Issuer accounts and all open authorization holds."""
    if state.issuer is None:
        raise HTTPException(status_code=503, detail="Issuer not seeded")
    return {
        "issuer_id": state.issuer.issuer_id,
        "name": state.issuer.name,
        "consumer_accounts": {
            k: v.model_dump() for k, v in state.issuer.consumer_accounts.items()
        },
        "authorization_holds": state.issuer.authorization_holds,
        "hold_count": len(state.issuer.authorization_holds),
        "posted_transaction_count": len(state.issuer.posted_transactions),
        "score": state.score,
        "rank": scoring_agent.get_rank(state.score),
        "message": "Issuer account summary",
        "timestamp": _ts(),
    }


@router.post("/start")
def game_start():
    """Wipes all state, reseeds from scratch, and starts a new game."""
    reset()
    return {
        "status": "started",
        "message": "New game started. Good luck!",
        "score": 0,
        "rank": scoring_agent.get_rank(0),
        "consumers_seeded": len(state.consumers),
        "merchants_seeded": len(state.merchants),
        "timestamp": _ts(),
    }


@router.post("/reset")
def game_reset():
    """Wipes all state and reseeds from scratch."""
    reset()
    return {
        "status": "reset",
        "message": "Game reset. All progress lost.",
        "score": 0,
        "rank": scoring_agent.get_rank(0),
        "consumers_seeded": len(state.consumers),
        "merchants_seeded": len(state.merchants),
        "timestamp": _ts(),
    }


@router.post("/leaderboard/submit")
def leaderboard_submit(body: SubmitRequest):
    """Submit the current score to the leaderboard under a player name."""
    name = body.player_name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="player_name must not be empty")
    if len(name) > 20:
        raise HTTPException(status_code=400, detail="player_name must be 20 characters or fewer")

    total = len(state.transactions)
    approved = sum(1 for t in state.transactions.values() if t.auth_code is not None)
    approval_rate = f"{round(approved / total * 100)}%" if total > 0 else "0%"

    entry = {
        "player_name": name,
        "score": state.score,
        "rank_title": scoring_agent.get_rank(state.score),
        "total_transactions": total,
        "approval_rate": approval_rate,
        "submitted_at": _ts(),
    }
    state.leaderboard.append(entry)

    sorted_board = sorted(
        state.leaderboard,
        key=lambda e: (-e["score"], e["submitted_at"]),
    )
    position = next(i + 1 for i, e in enumerate(sorted_board) if e is entry)

    return {
        "status": "submitted",
        "player_name": name,
        "score": state.score,
        "rank": scoring_agent.get_rank(state.score),
        "rank_title": scoring_agent.get_rank(state.score),
        "position": position,
        "message": "Score submitted to leaderboard",
        "timestamp": _ts(),
    }


@router.get("/leaderboard")
def get_leaderboard():
    """Returns the top 10 leaderboard entries sorted by score descending."""
    sorted_board = sorted(
        state.leaderboard,
        key=lambda e: (-e["score"], e["submitted_at"]),
    )
    top10 = sorted_board[:10]
    return {
        "total_entries": len(state.leaderboard),
        "leaderboard": [
            {"position": i + 1, **entry}
            for i, entry in enumerate(top10)
        ],
        "score": state.score,
        "rank": scoring_agent.get_rank(state.score),
        "message": "Top leaderboard entries",
        "timestamp": _ts(),
    }


@router.get("/events/log")
def events_log():
    """Returns all random events that have fired this session with aggregate stats."""
    events = [
        {**e, "timestamp": e.get("timestamp", _ts())}
        for e in state.event_log
    ]
    total = len(events)
    if total == 0:
        return {
            "total_events": 0,
            "events": [],
            "most_common": None,
            "points_from_events": 0,
            "score": state.score,
            "rank": scoring_agent.get_rank(state.score),
            "message": "No events fired yet",
            "timestamp": _ts(),
        }
    counts = Counter(e["event"] for e in events)
    most_common = counts.most_common(1)[0][0]
    points_total = sum(e.get("points", 0) for e in events)
    return {
        "total_events": total,
        "events": events,
        "most_common": most_common,
        "points_from_events": points_total,
        "score": state.score,
        "rank": scoring_agent.get_rank(state.score),
        "message": "Event log summary",
        "timestamp": _ts(),
    }


@router.get("/stats")
def game_stats():
    """Detailed game statistics computed fresh from state.transactions."""
    txns = list(state.transactions.values())
    total = len(txns)

    approved = sum(1 for t in txns if t.auth_code is not None)
    declined = sum(1 for t in txns if t.status == "declined")
    captured = sum(1 for t in txns if t.status in ("captured", "cleared", "settled"))
    voided = sum(1 for t in txns if t.status == "voided")
    settled = sum(1 for t in txns if t.status == "settled")

    approval_rate = f"{round(approved / total * 100)}%" if total > 0 else "0%"
    total_volume = round(sum(t.amount for t in txns), 2)
    avg_amount = round(total_volume / total, 2) if total > 0 else 0.0

    interchange = round(sum(t.interchange_fee or 0.0 for t in txns), 2)
    assessment = round(sum(t.assessment_fee or 0.0 for t in txns), 2)
    mdr = round(sum(t.mdr_fee or 0.0 for t in txns), 2)
    payouts = round(sum(t.merchant_payout or 0.0 for t in txns), 2)

    merchant_volumes: dict = {}
    merchant_counts: dict = {}
    for t in txns:
        mid = t.merchant_id
        merchant_volumes[mid] = merchant_volumes.get(mid, 0.0) + t.amount
        merchant_counts[mid] = merchant_counts.get(mid, 0) + 1

    best_merchant = None
    if merchant_volumes:
        best_mid = max(merchant_volumes, key=lambda k: merchant_volumes[k])
        m = state.merchants.get(best_mid)
        if m:
            best_merchant = {
                "merchant_id": best_mid,
                "merchant_name": m.merchant_name,
                "total_volume": round(merchant_volumes[best_mid], 2),
                "transaction_count": merchant_counts[best_mid],
            }

    token_to_consumer = {c.payment_token: c for c in state.consumers.values()}
    consumer_counts: dict = {}
    consumer_spent: dict = {}
    for t in txns:
        c = token_to_consumer.get(t.payment_token)
        if c:
            cid = c.consumer_id
            consumer_counts[cid] = consumer_counts.get(cid, 0) + 1
            consumer_spent[cid] = consumer_spent.get(cid, 0.0) + t.amount

    most_active_consumer = None
    if consumer_counts:
        best_cid = max(consumer_counts, key=lambda k: consumer_counts[k])
        c = state.consumers.get(best_cid)
        if c:
            most_active_consumer = {
                "consumer_id": best_cid,
                "name": c.name,
                "transaction_count": consumer_counts[best_cid],
                "total_spent": round(consumer_spent[best_cid], 2),
            }

    events = state.event_log
    random_events_fired = len(events)
    most_common_event = None
    if events:
        event_counts = Counter(e["event"] for e in events)
        most_common_event = event_counts.most_common(1)[0][0]

    return {
        "score": state.score,
        "rank": scoring_agent.get_rank(state.score),
        "total_transactions": total,
        "approved": approved,
        "declined": declined,
        "captured": captured,
        "voided": voided,
        "settled": settled,
        "approval_rate": approval_rate,
        "average_transaction_amount": avg_amount,
        "total_volume": total_volume,
        "total_interchange_fees": interchange,
        "total_assessment_fees": assessment,
        "total_mdr_fees": mdr,
        "total_merchant_payouts": payouts,
        "network_health": state.network_health,
        "best_merchant": best_merchant,
        "most_active_consumer": most_active_consumer,
        "random_events_fired": random_events_fired,
        "most_common_event": most_common_event,
        "message": "Game statistics",
        "timestamp": _ts(),
    }
