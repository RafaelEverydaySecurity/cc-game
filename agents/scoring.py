"""
Scoring agent — pure functions, no state ownership.

Tracks player score across the full payment lifecycle.
"""
from datetime import datetime


def get_rank(score: int) -> str:
    if score < 0:
        return "Flagged Account"
    if score < 50:
        return "Junior Analyst"
    if score < 150:
        return "Payment Processor"
    if score < 300:
        return "Senior Analyst"
    if score < 500:
        return "Risk Manager"
    return "Chief Payments Officer"


def award_points(action: str, points: int, reason: str, state) -> None:
    """Updates state.score and appends an entry to state.score_history."""
    state.score += points
    state.score_history.append({
        "action": action,
        "points": points,
        "reason": reason,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "running_total": state.score,
    })
