from __future__ import annotations

import random

from asimon.ctf.models import SolvePathScoreInput
from asimon.ctf.scoring import score_path
from asimon.dispatcher.config import WorkerConfig


def choose_worker(candidates: list[WorkerConfig], running_counts: dict[str, int]) -> list[WorkerConfig]:
    if not candidates:
        return []
    max_running = max((running_counts.get(worker.name, 0) for worker in candidates), default=0)
    grouped = sorted(
        candidates,
        key=lambda worker: (
            worker.priority,
            -_worker_path_score(worker, running_counts.get(worker.name, 0), max_running),
            random.random(),
        ),
    )
    return grouped


def _worker_path_score(worker: WorkerConfig, running_count: int, max_running_count: int) -> float:
    utilization = running_count / worker.max_running
    relative_load = running_count / max(max_running_count, 1)
    path = SolvePathScoreInput(
        clue_support=1.0 if "explore" in worker.task_types else 0.7,
        flag_proximity=1.0 if "bootstrap" in worker.task_types else 0.8,
        history_success=1.0 - min(utilization, 1.0),
        estimated_cost=min(relative_load, 1.0),
        risk_level=min(worker.priority / 10, 1.0),
    )
    return score_path(path)
