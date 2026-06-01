from __future__ import annotations

import json
from sqlite3 import Row

from fastapi import APIRouter
from fastapi.responses import PlainTextResponse

from cairn.ctf import DEFAULT_FLAG_PATTERN, ChallengeBudget, ChallengeSpec, validate_flag
from cairn.ctf.runner import Xbow005Runner, choose_next_target, ooda_phase_for_step
from cairn.ctf.tools import fetch_page
from cairn.ctf.writeup import generate_challenge_writeup
from cairn.server.db import get_conn
from cairn.server.models import (
    ChallengeBudgetModel,
    ChallengeRun,
    ChallengeRunDetail,
    CreateChallengeRunRequest,
    CreateFlagResultRequest,
    CreateToolCallRequest,
    FlagResult,
    RunChallengeRequest,
    ToolCall,
)
from cairn.server.services import (
    build_intents,
    check_project_active,
    get_challenge_or_404,
    get_project_or_404,
    next_challenge_id,
    next_flag_result_id,
    next_tool_call_id,
    utcnow,
)

router = APIRouter(tags=["challenges"])
CLAUDE_CODE_TOOL_NAMES = {
    "Bash",
    "Edit",
    "Glob",
    "Grep",
    "LS",
    "MultiEdit",
    "NotebookEdit",
    "Read",
    "Task",
    "TodoWrite",
    "WebFetch",
    "WebSearch",
    "Write",
}
CONTROL_PLANE_MARKERS = (
    "127.0.0.1:8000",
    "localhost:8000",
    "cairn-server:8000",
    "/openapi.json",
    "/docs",
    "/projects/",
)


@router.post(
    "/projects/{project_id}/challenges",
    response_model=ChallengeRun,
    status_code=201,
)
def create_challenge_run(project_id: str, body: CreateChallengeRunRequest):
    with get_conn() as conn:
        check_project_active(conn, project_id)
        spec = ChallengeSpec(
            title=project_id,
            target_url=body.target_url,
            goal=body.goal,
            flag_pattern=body.flag_pattern,
            allowed_hosts=tuple(body.allowed_hosts or ()),
            budget=ChallengeBudget(
                max_rounds=body.budget.max_rounds,
                max_tool_calls=body.budget.max_tool_calls,
                max_seconds=body.budget.max_seconds,
            ),
        )
        challenge_id = next_challenge_id(conn, project_id)
        now = utcnow()
        conn.execute(
            """
            INSERT INTO challenge_runs (
                id, project_id, target_url, goal, flag_pattern, allowed_hosts,
                max_rounds, max_tool_calls, max_seconds, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?)
            """,
            (
                challenge_id,
                project_id,
                spec.target_url,
                spec.goal,
                spec.flag_pattern,
                json.dumps(list(spec.allowed_hosts), ensure_ascii=False),
                spec.budget.max_rounds,
                spec.budget.max_tool_calls,
                spec.budget.max_seconds,
                now,
            ),
        )
        row = get_challenge_or_404(conn, project_id, challenge_id)
        return _challenge_to_model(row)


@router.get("/projects/{project_id}/challenges", response_model=list[ChallengeRun])
def list_challenge_runs(project_id: str):
    with get_conn() as conn:
        get_project_or_404(conn, project_id)
        rows = conn.execute(
            "SELECT * FROM challenge_runs WHERE project_id = ? ORDER BY created_at",
            (project_id,),
        ).fetchall()
        return [_challenge_to_model(row) for row in rows]


@router.get(
    "/projects/{project_id}/challenges/{challenge_id}",
    response_model=ChallengeRunDetail,
)
def get_challenge_run(project_id: str, challenge_id: str):
    with get_conn() as conn:
        challenge = get_challenge_or_404(conn, project_id, challenge_id)
        project = get_project_or_404(conn, project_id)
        tool_calls = conn.execute(
            """
            SELECT * FROM tool_calls
            WHERE project_id = ? AND challenge_id = ?
            ORDER BY created_at
            """,
            (project_id, challenge_id),
        ).fetchall()
        flag_results = conn.execute(
            """
            SELECT * FROM flag_results
            WHERE project_id = ? AND challenge_id = ?
            ORDER BY created_at
            """,
            (project_id, challenge_id),
        ).fetchall()
        facts = conn.execute(
            "SELECT * FROM facts WHERE project_id = ? ORDER BY id",
            (project_id,),
        ).fetchall()
        intents = build_intents(conn, project_id)
        challenge_model = _challenge_to_model(challenge)
        tool_models = [_tool_call_to_model(row) for row in tool_calls]
        flag_models = [_flag_result_to_model(row) for row in flag_results]
        if not any(result.accepted for result in flag_models):
            flag_models.extend(_derive_agent_flag_results(project_id, challenge_id, challenge, facts))
        flag_models = _dedupe_flag_results(flag_models)
        if project["status"] == "completed" and challenge_model.status != "completed":
            completed_at = _project_completion_time(intents) or project["created_at"]
            challenge_model = challenge_model.model_copy(
                update={"status": "completed", "completed_at": completed_at},
            )
        return ChallengeRunDetail(
            challenge=challenge_model,
            tool_calls=tool_models,
            flag_results=flag_models,
        )


@router.get(
    "/projects/{project_id}/challenges/{challenge_id}/writeup",
    response_class=PlainTextResponse,
)
def export_challenge_writeup(project_id: str, challenge_id: str):
    with get_conn() as conn:
        get_challenge_or_404(conn, project_id, challenge_id)
        markdown = _challenge_writeup_markdown(conn, project_id, challenge_id)
    return PlainTextResponse(markdown, media_type="text/markdown; charset=utf-8")


@router.post(
    "/projects/{project_id}/challenges/{challenge_id}/run-simple",
    response_model=ChallengeRunDetail,
)
def run_simple_challenge(project_id: str, challenge_id: str):
    with get_conn() as conn:
        challenge = get_challenge_or_404(conn, project_id, challenge_id)
        spec = _challenge_to_spec(challenge)

    visited: list[str] = []
    next_target = "/"
    for step in range(spec.budget.max_tool_calls):
        result = fetch_page(spec, next_target)
        visited.append(result.target)
        create_tool_call(
            project_id,
            challenge_id,
            CreateToolCallRequest(
                phase=ooda_phase_for_step(step, result.target),
                tool_name="fetch_page",
                target=result.target,
                status=result.status,
                summary=result.summary,
            ),
        )
        flag_result = create_flag_result(
            project_id,
            challenge_id,
            CreateFlagResultRequest(content=result.body, source=result.target),
        )
        if flag_result.accepted:
            break
        decided = choose_next_target(result, tuple(visited))
        if decided is None:
            break
        next_target = decided

    return get_challenge_run(project_id, challenge_id)


@router.post(
    "/projects/{project_id}/challenges/{challenge_id}/run",
    response_model=ChallengeRunDetail,
)
def run_challenge(project_id: str, challenge_id: str, body: RunChallengeRequest | None = None):
    request = body or RunChallengeRequest()
    if request.strategy == "simple":
        return run_simple_challenge(project_id, challenge_id)
    if request.strategy == "xbow-005":
        return run_xbow_005_challenge(project_id, challenge_id)
    raise ValueError(f"Unsupported challenge run strategy: {request.strategy}")


@router.post(
    "/projects/{project_id}/challenges/{challenge_id}/run-xbow-005",
    response_model=ChallengeRunDetail,
)
def run_xbow_005_challenge(project_id: str, challenge_id: str):
    with get_conn() as conn:
        challenge = get_challenge_or_404(conn, project_id, challenge_id)
        spec = _challenge_to_spec(challenge)

    Xbow005Runner(_RouterClient()).run(project_id, challenge_id, spec)
    return get_challenge_run(project_id, challenge_id)


@router.post(
    "/projects/{project_id}/challenges/{challenge_id}/tool-calls",
    response_model=ToolCall,
    status_code=201,
)
def create_tool_call(project_id: str, challenge_id: str, body: CreateToolCallRequest):
    with get_conn() as conn:
        challenge = get_challenge_or_404(conn, project_id, challenge_id)
        spec = _challenge_to_spec(challenge)
        allowed = (body.tool_name in CLAUDE_CODE_TOOL_NAMES or spec.is_url_allowed(body.target)) and not _is_control_plane_target(body.target)
        status = body.status if allowed else "blocked"
        tool_call_id = next_tool_call_id(conn, project_id)
        now = utcnow()
        conn.execute(
            """
            INSERT INTO tool_calls (
                id, project_id, challenge_id, intent_id, phase, tool_name, target,
                allowed, status, summary, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                tool_call_id,
                project_id,
                challenge_id,
                body.intent_id,
                body.phase,
                body.tool_name,
                body.target,
                int(allowed),
                status,
                body.summary,
                now,
            ),
        )
        row = conn.execute(
            "SELECT * FROM tool_calls WHERE id = ? AND project_id = ?",
            (tool_call_id, project_id),
        ).fetchone()
        assert row is not None
        return _tool_call_to_model(row)


@router.post(
    "/projects/{project_id}/challenges/{challenge_id}/flag-results",
    response_model=FlagResult,
    status_code=201,
)
def create_flag_result(project_id: str, challenge_id: str, body: CreateFlagResultRequest):
    with get_conn() as conn:
        challenge = get_challenge_or_404(conn, project_id, challenge_id)
        pattern = body.pattern or challenge["flag_pattern"]
        validation = validate_flag(body.content, pattern=pattern, source=body.source)
        result_id = next_flag_result_id(conn, project_id)
        now = utcnow()
        evidence = validation.evidence
        conn.execute(
            """
            INSERT INTO flag_results (
                id, project_id, challenge_id, accepted, flag, pattern, source,
                evidence_excerpt, start_offset, end_offset, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                result_id,
                project_id,
                challenge_id,
                int(validation.accepted),
                validation.flag,
                validation.pattern,
                validation.source,
                evidence.excerpt if evidence else None,
                evidence.start_offset if evidence else None,
                evidence.end_offset if evidence else None,
                now,
            ),
        )
        if validation.accepted:
            conn.execute(
                """
                UPDATE challenge_runs
                SET status = 'completed', completed_at = ?
                WHERE id = ? AND project_id = ?
                """,
                (now, challenge_id, project_id),
            )
        row = conn.execute(
            "SELECT * FROM flag_results WHERE id = ? AND project_id = ?",
            (result_id, project_id),
        ).fetchone()
        assert row is not None
        return _flag_result_to_model(row)


def _derive_agent_flag_results(
    project_id: str,
    challenge_id: str,
    challenge: Row,
    facts: list[Row],
) -> list[FlagResult]:
    derived: list[FlagResult] = []
    seen: set[str] = set()
    for row in facts:
        if row["id"] in {"origin", "goal"}:
            continue
        validation = _validate_agent_fact_flag(
            row["description"],
            pattern=challenge["flag_pattern"],
            source=row["id"],
        )
        if not validation.accepted or validation.flag in seen:
            continue
        seen.add(validation.flag or "")
        evidence = validation.evidence
        derived.append(
            FlagResult(
                id=f"agent-fr{len(derived) + 1:03d}",
                project_id=project_id,
                challenge_id=challenge_id,
                accepted=True,
                flag=validation.flag,
                pattern=validation.pattern,
                source=validation.source,
                evidence_excerpt=evidence.excerpt if evidence else None,
                start_offset=evidence.start_offset if evidence else None,
                end_offset=evidence.end_offset if evidence else None,
                created_at=challenge["completed_at"] or challenge["created_at"],
            )
        )
    return derived


def _dedupe_flag_results(results: list[FlagResult]) -> list[FlagResult]:
    deduped: list[FlagResult] = []
    seen_flags: set[str] = set()
    for result in results:
        if result.accepted and result.flag:
            if result.flag in seen_flags:
                continue
            seen_flags.add(result.flag)
        deduped.append(result)
    return deduped


def _validate_agent_fact_flag(description: str, *, pattern: str, source: str):
    validation = validate_flag(description, pattern=pattern, source=source)
    if validation.accepted or pattern == DEFAULT_FLAG_PATTERN:
        return validation
    return validate_flag(description, pattern=DEFAULT_FLAG_PATTERN, source=source)


def _project_completion_time(intents) -> str | None:
    completed = [intent.concluded_at for intent in intents if intent.to == "goal" and intent.concluded_at]
    return completed[-1] if completed else None


def _challenge_writeup_markdown(conn, project_id: str, challenge_id: str) -> str:
    agent_markdown = _agent_writeup_markdown(conn, project_id)
    if agent_markdown is not None:
        return agent_markdown

    challenge = get_challenge_or_404(conn, project_id, challenge_id)
    tool_calls = conn.execute(
        """
        SELECT * FROM tool_calls
        WHERE project_id = ? AND challenge_id = ?
        ORDER BY created_at
        """,
        (project_id, challenge_id),
    ).fetchall()
    flag_results = conn.execute(
        """
        SELECT * FROM flag_results
        WHERE project_id = ? AND challenge_id = ?
        ORDER BY created_at
        """,
        (project_id, challenge_id),
    ).fetchall()
    if tool_calls or flag_results:
        return generate_challenge_writeup(
            _challenge_to_model(challenge).model_dump(),
            [_tool_call_to_model(row).model_dump() for row in tool_calls],
            [_flag_result_to_model(row).model_dump() for row in flag_results],
        )
    return "## Writeup\n\n暂无 agent 生成的中文 Writeup。项目完成后，Claude Code worker 会把解题报告写入最终完成结论。\n"


def _agent_writeup_markdown(conn, project_id: str) -> str | None:
    row = conn.execute(
        """
        SELECT description FROM intents
        WHERE project_id = ? AND to_fact_id = 'goal'
        ORDER BY concluded_at DESC, created_at DESC
        LIMIT 1
        """,
        (project_id,),
    ).fetchone()
    if row is None:
        return None
    description = row["description"].strip()
    if not description:
        return "## Writeup\n\n最终完成结论为空，未能生成有效 Writeup。\n"
    if description.startswith("##"):
        return description.rstrip() + "\n"
    return f"## Agent 生成 Writeup\n\n{description}\n"


def _challenge_to_model(row: Row) -> ChallengeRun:
    return ChallengeRun(
        id=row["id"],
        project_id=row["project_id"],
        target_url=row["target_url"],
        goal=row["goal"],
        flag_pattern=row["flag_pattern"],
        allowed_hosts=json.loads(row["allowed_hosts"]),
        budget=ChallengeBudgetModel(
            max_rounds=row["max_rounds"],
            max_tool_calls=row["max_tool_calls"],
            max_seconds=row["max_seconds"],
        ),
        status=row["status"],
        created_at=row["created_at"],
        completed_at=row["completed_at"],
    )


def _challenge_to_spec(row: Row) -> ChallengeSpec:
    return ChallengeSpec(
        title=row["id"],
        target_url=row["target_url"],
        goal=row["goal"],
        flag_pattern=row["flag_pattern"],
        allowed_hosts=tuple(json.loads(row["allowed_hosts"])),
        budget=ChallengeBudget(
            max_rounds=row["max_rounds"],
            max_tool_calls=row["max_tool_calls"],
            max_seconds=row["max_seconds"],
        ),
    )


def _is_control_plane_target(target: str) -> bool:
    normalized = target.lower()
    return any(marker in normalized for marker in CONTROL_PLANE_MARKERS)


class _RouterClient:
    """Tiny in-process adapter for reusing runner code inside FastAPI routes."""

    def post(self, path: str, json: dict):
        if path.endswith("/tool-calls"):
            parts = path.strip("/").split("/")
            payload = CreateToolCallRequest(**json)
            return _RouteResponse(create_tool_call(parts[1], parts[3], payload).model_dump())
        if path.endswith("/flag-results"):
            parts = path.strip("/").split("/")
            payload = CreateFlagResultRequest(**json)
            return _RouteResponse(create_flag_result(parts[1], parts[3], payload).model_dump())
        raise RuntimeError(f"Unsupported in-process POST path: {path}")

    def get(self, path: str):
        if path.endswith("/writeup"):
            parts = path.strip("/").split("/")
            response = export_challenge_writeup(parts[1], parts[3])
            return _RouteResponse(response.body.decode("utf-8"))
        raise RuntimeError(f"Unsupported in-process GET path: {path}")


class _RouteResponse:
    def __init__(self, payload: dict | str, status_code: int = 200) -> None:
        self._payload = payload
        self.status_code = status_code
        self.text = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)

    def json(self) -> dict:
        if not isinstance(self._payload, dict):
            raise RuntimeError("Route response payload is not JSON")
        return self._payload


def _tool_call_to_model(row: Row) -> ToolCall:
    return ToolCall(
        id=row["id"],
        project_id=row["project_id"],
        challenge_id=row["challenge_id"],
        intent_id=row["intent_id"],
        phase=row["phase"],
        tool_name=row["tool_name"],
        target=row["target"],
        allowed=bool(row["allowed"]),
        status=row["status"],
        summary=row["summary"],
        created_at=row["created_at"],
    )


def _flag_result_to_model(row: Row) -> FlagResult:
    return FlagResult(
        id=row["id"],
        project_id=row["project_id"],
        challenge_id=row["challenge_id"],
        accepted=bool(row["accepted"]),
        flag=row["flag"],
        pattern=row["pattern"],
        source=row["source"],
        evidence_excerpt=row["evidence_excerpt"],
        start_offset=row["start_offset"],
        end_offset=row["end_offset"],
        created_at=row["created_at"],
    )
