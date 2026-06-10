from __future__ import annotations

from asimon.ctf.models import SolvePathScoreInput


def score_path(path: SolvePathScoreInput) -> float:
    """Score a candidate solve path; higher scores should be tried earlier."""

    clue_support = _bounded(path.clue_support, "clue_support")
    flag_proximity = _bounded(path.flag_proximity, "flag_proximity")
    history_success = _bounded(path.history_success, "history_success")
    estimated_cost = _bounded(path.estimated_cost, "estimated_cost")
    risk_level = _bounded(path.risk_level, "risk_level")

    return (
        0.35 * clue_support
        + 0.25 * flag_proximity
        + 0.20 * history_success
        - 0.10 * estimated_cost
        - 0.10 * risk_level
    )


def _bounded(value: float, name: str) -> float:
    if not 0 <= value <= 1:
        raise ValueError(f"{name} must be between 0 and 1")
    return value
