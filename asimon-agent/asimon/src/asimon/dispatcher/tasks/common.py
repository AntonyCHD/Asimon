from __future__ import annotations

import logging
import time
import uuid
import json
from dataclasses import dataclass
from typing import Any

from asimon.dispatcher.config import WorkerConfig
from asimon.dispatcher.prompting import format_json_block
from asimon.dispatcher.protocol.client import CairnClient
from asimon.dispatcher.runtime.cancellation import TaskCancellation
from asimon.dispatcher.runtime.containers import ContainerManager
from asimon.dispatcher.runtime.heartbeat import HeartbeatLease
from asimon.dispatcher.runtime.process import ProcessResult
from asimon.server.models import ChallengeRun

HEALTHCHECK_COMMUNICATE_GRACE_SECONDS = 10
PROCESS_COMMUNICATE_GRACE_SECONDS = 15
LOG_PREVIEW_LIMIT = 1200
GRAPH_SNAPSHOT_ROOT = "/tmp/asimon-prompts"
LOG = logging.getLogger(__name__)


@dataclass(slots=True)
class HealthcheckRun:
    result: ProcessResult
    duration_ms: int


@dataclass(slots=True)
class ConcludeWriteResult:
    status: str
    fact_id: str | None = None


def preview(text: str, limit: int = LOG_PREVIEW_LIMIT) -> str:
    compact = " ".join(text.split())
    if len(compact) <= limit:
        return compact
    return compact[:limit] + "..."


def did_timeout(result: ProcessResult) -> bool:
    return not result.cancelled and (result.timed_out or result.returncode in (124, 137))


def cancel_reason(result: ProcessResult, cancellation: TaskCancellation | None = None) -> str | None:
    if result.cancelled:
        return result.cancel_reason or "cancelled"
    if cancellation is not None:
        return cancellation.reason
    return None


def communicate_timeout(timeout_seconds: int, grace_seconds: int = PROCESS_COMMUNICATE_GRACE_SECONDS) -> int:
    return timeout_seconds + grace_seconds


def write_graph_snapshot_reference(
    container_manager: ContainerManager,
    container_name: str,
    graph_yaml: str,
    *,
    phase: str,
) -> str:
    path = f"{GRAPH_SNAPSHOT_ROOT}/{phase}-{uuid.uuid4().hex[:12]}/graph.yaml"
    container_manager.write_text_file(container_name, path, graph_yaml)
    return (
        "The graph YAML snapshot is stored in this file inside the current container:\n\n"
        f"{path}\n\n"
        "Before using the graph, read the entire file and treat its contents as the YAML snapshot "
        "for this Graph section."
    )


def run_healthcheck(
    container_manager: ContainerManager,
    container_name: str,
    worker: WorkerConfig,
    command: list[str],
    *,
    timeout_seconds: int,
    lease: HeartbeatLease | None = None,
    cancellation: TaskCancellation | None = None,
) -> HealthcheckRun:
    process = container_manager.build_exec_process(
        container_name,
        dict(worker.env),
        command,
        timeout_seconds=timeout_seconds,
    )
    process.start()
    if lease is not None:
        lease.attach_process(process)
    if cancellation is not None:
        cancellation.attach_process(process)
    started = time.perf_counter()
    try:
        result = process.communicate(timeout=communicate_timeout(timeout_seconds, HEALTHCHECK_COMMUNICATE_GRACE_SECONDS))
    finally:
        if lease is not None:
            lease.attach_process(None)
        if cancellation is not None:
            cancellation.attach_process(None)
    duration_ms = int((time.perf_counter() - started) * 1000)
    return HealthcheckRun(result=result, duration_ms=duration_ms)


def run_worker_process(
    container_manager: ContainerManager,
    container_name: str,
    worker: WorkerConfig,
    argv: list[str],
    *,
    phase: str,
    timeout_seconds: int,
    lease: HeartbeatLease | None = None,
    cancellation: TaskCancellation | None = None,
) -> ProcessResult:
    LOG.info(
        "starting container exec container=%s worker=%s phase=%s timeout=%ss",
        container_name,
        worker.name,
        phase,
        timeout_seconds,
    )
    process = container_manager.build_exec_process(
        container_name,
        dict(worker.env),
        argv,
        timeout_seconds=timeout_seconds,
    )
    process.start()
    if lease is not None:
        lease.attach_process(process)
    if cancellation is not None:
        cancellation.attach_process(process)
    try:
        return process.communicate(timeout=communicate_timeout(timeout_seconds))
    finally:
        if lease is not None:
            lease.attach_process(None)
        if cancellation is not None:
            cancellation.attach_process(None)


def record_worker_tool_events(
    client: CairnClient,
    project_id: str,
    worker_name: str,
    phase: str,
    events: list[dict[str, Any]],
    *,
    intent_id: str | None = None,
) -> None:
    if not events:
        return
    try:
        challenges = client.list_challenges(project_id)
    except Exception as exc:
        LOG.warning("tool event record skipped project=%s worker=%s phase=%s error=%s", project_id, worker_name, phase, exc)
        return
    if not challenges:
        LOG.info("tool event record skipped because project has no challenge project=%s worker=%s phase=%s", project_id, worker_name, phase)
        return
    challenge = challenges[-1]
    for event in events:
        tool_name = _compact_tool_text(str(event.get("tool_name") or "claude_tool"), 80)
        tool_input = event.get("input") if isinstance(event.get("input"), dict) else {}
        target = _tool_target(tool_name, tool_input)
        summary = _tool_summary(worker_name, phase, tool_name, tool_input)
        response = client.create_tool_call(
            project_id,
            challenge.id,
            intent_id=intent_id,
            phase="act",
            tool_name=tool_name,
            target=target,
            status="success",
            summary=summary,
        )
        if not response.ok:
            LOG.warning(
                "tool event write failed project=%s challenge=%s worker=%s tool=%s status=%s body=%s",
                project_id,
                challenge.id,
                worker_name,
                tool_name,
                response.status_code,
                response.text,
            )


def project_challenge_timeout(client: CairnClient, project_id: str, fallback_seconds: int) -> int:
    try:
        challenges = client.list_challenges(project_id)
    except Exception as exc:
        LOG.warning("challenge timeout lookup failed project=%s fallback=%ss error=%s", project_id, fallback_seconds, exc)
        return fallback_seconds
    if not challenges:
        return fallback_seconds
    return max(1, int(challenges[-1].budget.max_seconds))


def project_challenge_context(client: CairnClient, project_id: str) -> str:
    try:
        challenges = client.list_challenges(project_id)
    except Exception as exc:
        LOG.warning("challenge context lookup failed project=%s error=%s", project_id, exc)
        return format_challenge_context(None, lookup_error=str(exc))
    if not challenges:
        return format_challenge_context(None)
    return format_challenge_context(challenges[-1])


def format_challenge_context(challenge: ChallengeRun | None, *, lookup_error: str | None = None) -> str:
    if challenge is None:
        payload: dict[str, Any] = {
            "available": False,
            "note": "No challenge metadata is attached to this project yet. Use Origin, Goal, and graph facts.",
        }
        if lookup_error:
            payload["lookup_error"] = preview(lookup_error, 300)
        return format_json_block(payload)

    return format_json_block(
        {
            "available": True,
            "id": challenge.id,
            "challenge_type": challenge.challenge_type,
            "target_url": challenge.target_url,
            "goal": challenge.goal,
            "flag_pattern": challenge.flag_pattern,
            "allowed_hosts": challenge.allowed_hosts,
            "budget": challenge.budget.model_dump(),
            "status": challenge.status,
            "created_at": challenge.created_at,
            "completed_at": challenge.completed_at,
        }
    )


def _tool_target(tool_name: str, tool_input: dict[str, Any]) -> str:
    for key in ("command", "file_path", "path", "pattern", "url"):
        value = tool_input.get(key)
        if isinstance(value, str) and value.strip():
            return _compact_tool_text(value, 220)
    if tool_input:
        return _compact_tool_text(json.dumps(tool_input, ensure_ascii=False, sort_keys=True), 220)
    return tool_name


def _tool_summary(worker_name: str, phase: str, tool_name: str, tool_input: dict[str, Any]) -> str:
    if tool_input:
        payload = json.dumps(tool_input, ensure_ascii=False, sort_keys=True)
        return _compact_tool_text(f"{worker_name} {phase} invoked Claude Code tool {tool_name}: {payload}", 700)
    return f"{worker_name} {phase} invoked Claude Code tool {tool_name}"


def _compact_tool_text(value: str, limit: int) -> str:
    text = " ".join(value.split())
    if not text:
        return "unknown"
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def project_allows_conclude_fallback(client: CairnClient, project_id: str, *, worker_name: str, intent_id: str) -> bool:
    project = client.get_project(project_id)
    if project.project.status == "active":
        return True
    LOG.info(
        "skip conclude fallback because project is no longer active project=%s intent=%s worker=%s status=%s",
        project_id,
        intent_id,
        worker_name,
        project.project.status,
    )
    return False


def best_effort_release_reason(client: CairnClient, project_id: str, worker_name: str) -> None:
    response = client.release_reason(project_id, worker_name)
    if not response.ok and response.status_code not in (403, 409):
        LOG.warning(
            "reason release failed project=%s worker=%s status=%s",
            project_id,
            worker_name,
            response.status_code,
        )
    elif response.ok:
        LOG.info("released reason project=%s worker=%s", project_id, worker_name)
    else:
        LOG.info(
            "reason release skipped project=%s worker=%s status=%s",
            project_id,
            worker_name,
            response.status_code,
        )


def write_conclude_result(
    client: CairnClient,
    project_id: str,
    intent_id: str,
    worker_name: str,
    description: str,
    *,
    source: str,
    phase_ms: int,
    total_ms: int | None = None,
    ooda_phase: str | None = "reflect",
    ooda_cycle: int | None = None,
) -> str:
    return write_conclude_result_with_fact_id(
        client,
        project_id,
        intent_id,
        worker_name,
        description,
        source=source,
        phase_ms=phase_ms,
        total_ms=total_ms,
        ooda_phase=ooda_phase,
        ooda_cycle=ooda_cycle,
    ).status


def write_conclude_result_with_fact_id(
    client: CairnClient,
    project_id: str,
    intent_id: str,
    worker_name: str,
    description: str,
    *,
    source: str,
    phase_ms: int,
    total_ms: int | None = None,
    ooda_phase: str | None = "reflect",
    ooda_cycle: int | None = None,
) -> ConcludeWriteResult:
    response = client.conclude_ooda(
        project_id,
        intent_id,
        worker_name,
        description,
        ooda_phase=ooda_phase,
        ooda_cycle=ooda_cycle,
    )
    if response.ok:
        fact_id: str | None = None
        if isinstance(response.data, dict):
            fact = response.data.get("fact")
            if isinstance(fact, dict):
                candidate = fact.get("id")
                if isinstance(candidate, str) and candidate:
                    fact_id = candidate
        if total_ms is None:
            LOG.info(
                "intent concluded project=%s intent=%s worker=%s source=%s phase_ms=%s",
                project_id,
                intent_id,
                worker_name,
                source,
                phase_ms,
            )
        else:
            LOG.info(
                "intent concluded project=%s intent=%s worker=%s source=%s phase_ms=%s total_ms=%s",
                project_id,
                intent_id,
                worker_name,
                source,
                phase_ms,
                total_ms,
            )
        return ConcludeWriteResult(status="success", fact_id=fact_id)
    if response.status_code == 403:
        LOG.info(
            "project became inactive during conclude project=%s intent=%s worker=%s",
            project_id,
            intent_id,
            worker_name,
        )
    else:
        LOG.warning(
            "conclude write failed project=%s intent=%s worker=%s status=%s body=%s",
            project_id,
            intent_id,
            worker_name,
            response.status_code,
            response.text,
        )
    best_effort_release(client, project_id, intent_id, worker_name)
    return ConcludeWriteResult(status="failed", fact_id=None)


def best_effort_release(client: CairnClient, project_id: str, intent_id: str, worker_name: str) -> None:
    response = client.release(project_id, intent_id, worker_name)
    if not response.ok and response.status_code not in (403, 409):
        LOG.warning(
            "release failed project=%s intent=%s worker=%s status=%s",
            project_id,
            intent_id,
            worker_name,
            response.status_code,
        )
    elif response.ok:
        LOG.info("released intent project=%s intent=%s worker=%s", project_id, intent_id, worker_name)
    else:
        LOG.info(
            "release skipped project=%s intent=%s worker=%s status=%s",
            project_id,
            intent_id,
            worker_name,
            response.status_code,
        )
