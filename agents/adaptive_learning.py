from datetime import datetime
import agents.fraud_detector as fraud_detector


def record_correct_decision(decision_type: str, risk_score: int, signals: list, state) -> None:
    if not state.adaptive_learning.enabled:
        return
    state.adaptive_learning.total_correct_decisions += 1
    _append_log(state, "correct", decision_type, risk_score, signals)
    _update_accuracy(state)
    adjust_threshold(decision_type, risk_score, state)


def record_incorrect_decision(decision_type: str, risk_score: int, signals: list, state) -> None:
    if not state.adaptive_learning.enabled:
        return
    state.adaptive_learning.total_incorrect_decisions += 1
    _append_log(state, "incorrect", decision_type, risk_score, signals)
    _update_accuracy(state)
    adjust_threshold(decision_type, risk_score, state)


def adjust_threshold(decision_type: str, risk_score: int, state) -> None:
    if not state.adaptive_learning.enabled:
        return

    old = state.risk_threshold
    if decision_type in ("fraud_missed", "fraud_missed_in_review"):
        state.risk_threshold = max(10, old - 2)
        reason = "fraud_missed — threshold lowered to catch more fraud"
    elif decision_type in ("false_positive", "false_positive_in_review"):
        state.risk_threshold = min(90, old + 1)
        reason = "false_positive — threshold raised to reduce false positives"
    else:
        return

    state.threshold_manually_overridden = True
    now = datetime.utcnow().isoformat() + "Z"
    state.adaptive_learning.threshold_adjustments += 1
    state.adaptive_learning.last_adjustment = now
    state.adaptive_learning.learning_log.append({
        "decision": "adjustment",
        "type": "threshold_adjustment",
        "reason": reason,
        "old_threshold": old,
        "new_threshold": state.risk_threshold,
        "timestamp": now,
    })


def get_learning_summary(state) -> dict:
    al = state.adaptive_learning
    total = al.total_correct_decisions + al.total_incorrect_decisions

    decisions = [e for e in al.learning_log if e.get("decision") in ("correct", "incorrect")]
    last5 = decisions[-5:]
    correct_count = sum(1 for e in last5 if e["decision"] == "correct")
    incorrect_count = sum(1 for e in last5 if e["decision"] == "incorrect")

    if len(last5) >= 4 and correct_count >= 4:
        trend = "improving"
    elif len(last5) >= 2 and incorrect_count >= 2:
        trend = "degrading"
    else:
        trend = "stable"

    return {
        "enabled": al.enabled,
        "total_decisions": total,
        "correct": al.total_correct_decisions,
        "incorrect": al.total_incorrect_decisions,
        "accuracy_rate": f"{round(al.accuracy_rate, 1)}%" if total > 0 else "0%",
        "threshold_adjustments": al.threshold_adjustments,
        "current_threshold": fraud_detector.get_risk_threshold(state),
        "last_adjustment": al.last_adjustment,
        "trend": trend,
    }


def _append_log(state, decision: str, decision_type: str, risk_score: int, signals: list) -> None:
    state.adaptive_learning.learning_log.append({
        "decision": decision,
        "type": decision_type,
        "risk_score": risk_score,
        "signals": signals,
        "timestamp": datetime.utcnow().isoformat() + "Z",
    })


def _update_accuracy(state) -> None:
    al = state.adaptive_learning
    total = al.total_correct_decisions + al.total_incorrect_decisions
    if total > 0:
        al.accuracy_rate = round(al.total_correct_decisions / total * 100, 2)
