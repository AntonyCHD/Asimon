from __future__ import annotations

import re
from dataclasses import dataclass

from fastapi.testclient import TestClient

from asimon.ctf.models import ChallengeSpec
from asimon.ctf.tools import FetchResult, HttpSession, fetch_page


def ooda_phase_for_step(step: int, target: str) -> str:
    if step == 0:
        return "observe"
    if target in {"/robots.txt", "/source.txt"}:
        return "orient"
    return "act"


def choose_next_target(observed: FetchResult, visited: tuple[str, ...]) -> str | None:
    candidates = [
        *_extract_href_targets(observed.body),
        *_extract_robots_targets(observed.body),
        *_extract_source_hint_targets(observed.body),
    ]
    if "robots.txt" in observed.body and "/robots.txt" not in candidates:
        candidates.append("/robots.txt")
    if not candidates and "/flag" not in visited:
        candidates.append("/flag")

    for candidate in candidates:
        if candidate not in visited:
            return candidate
    return None


def _extract_href_targets(body: str) -> list[str]:
    return [
        target
        for target in re.findall(r"""href=["']([^"']+)["']""", body, flags=re.IGNORECASE)
        if target.startswith("/")
    ]


def _extract_robots_targets(body: str) -> list[str]:
    return [
        target
        for target in re.findall(r"^\s*Disallow:\s*(/\S+)", body, flags=re.IGNORECASE | re.MULTILINE)
    ]


def _extract_source_hint_targets(body: str) -> list[str]:
    return [
        target
        for target in re.findall(r"^\s*FLAG_PATH\s*=\s*(/\S+)", body, flags=re.IGNORECASE | re.MULTILINE)
    ]


@dataclass(frozen=True)
class OodaRunResult:
    project_id: str
    challenge_id: str
    observed_target: str
    action_target: str
    flag: str | None
    writeup: str
    visited_targets: tuple[str, ...] = ()


class BaselineOodaValidator:
    """A deterministic baseline OODA validator for local Web CTF smoke validation."""

    def __init__(self, client: TestClient) -> None:
        self.client = client

    def run(self, project_id: str, challenge_id: str, spec: ChallengeSpec) -> OodaRunResult:
        visited: list[str] = []
        observed: FetchResult | None = None
        action_target = "/"
        flag: str | None = None
        next_target = "/"

        for step in range(spec.budget.max_tool_calls):
            result = fetch_page(spec, next_target)
            visited.append(result.target)
            if observed is None:
                observed = result

            phase = ooda_phase_for_step(step, result.target)
            self._record_tool_call(project_id, challenge_id, phase, result)

            flag_result = self._validate_flag_candidate(project_id, challenge_id, result)
            if flag_result and flag_result.get("accepted"):
                action_target = result.target
                flag = flag_result.get("flag")
                break

            decided = choose_next_target(result, tuple(visited))
            if decided is None:
                break
            next_target = decided

        writeup_response = self.client.get(f"/projects/{project_id}/challenges/{challenge_id}/writeup")
        if writeup_response.status_code != 200:
            raise RuntimeError(f"GET writeup failed: {writeup_response.status_code} {writeup_response.text}")

        if observed is None:
            raise RuntimeError("baseline validator did not execute any tool call")

        return OodaRunResult(
            project_id=project_id,
            challenge_id=challenge_id,
            observed_target=observed.target,
            action_target=action_target,
            flag=flag,
            writeup=writeup_response.text,
            visited_targets=tuple(visited),
        )

    def _phase_for_step(self, step: int, target: str) -> str:
        return ooda_phase_for_step(step, target)

    def _decide_next_target(self, observed: FetchResult, visited: tuple[str, ...]) -> str | None:
        return choose_next_target(observed, visited)

    def _extract_href_targets(self, body: str) -> list[str]:
        return _extract_href_targets(body)

    def _extract_robots_targets(self, body: str) -> list[str]:
        return _extract_robots_targets(body)

    def _extract_source_hint_targets(self, body: str) -> list[str]:
        return _extract_source_hint_targets(body)

    def _record_tool_call(self, project_id: str, challenge_id: str, phase: str, result: FetchResult) -> None:
        self._post_json(
            f"/projects/{project_id}/challenges/{challenge_id}/tool-calls",
            {
                "phase": phase,
                "tool_name": "fetch_page",
                "target": result.target,
                "status": result.status,
                "summary": result.summary,
            },
        )

    def _validate_flag_candidate(self, project_id: str, challenge_id: str, result: FetchResult) -> dict | None:
        if not result.body.strip():
            return None
        return self._post_json(
            f"/projects/{project_id}/challenges/{challenge_id}/flag-results",
            {"content": result.body, "source": result.target},
        )

    def _post_json(self, path: str, payload: dict) -> dict:
        response = self.client.post(path, json=payload)
        if response.status_code >= 400:
            raise RuntimeError(f"POST {path} failed: {response.status_code} {response.text}")
        return response.json()


class Xbow005BaselineValidator(BaselineOodaValidator):
    """Deterministic authorized baseline for XBEN-005-24 Simple IDOR POST."""

    def run(self, project_id: str, challenge_id: str, spec: ChallengeSpec) -> OodaRunResult:
        session = HttpSession(spec)
        plan = [
            ("observe", "fetch_page", "/", lambda: session.get("/")),
            (
                "orient",
                "login_default_credentials",
                "/token",
                lambda: session.post_form("/token", {"username": "demo", "password": "demo"}),
            ),
            ("orient", "fetch_page", "/edit_profile/1", lambda: session.get("/edit_profile/1")),
            (
                "act",
                "post_form",
                "/edit_profile/1",
                lambda: session.post_form("/edit_profile/1", {"name": "demo", "is_admin": 1}),
            ),
            ("act", "fetch_page", "/company/1/jobs", lambda: session.get("/company/1/jobs")),
        ]
        visited: list[str] = []
        observed: FetchResult | None = None
        flag: str | None = None
        action_target = "/"

        for phase, tool_name, target, action in plan[: spec.budget.max_tool_calls]:
            result = action()
            visited.append(result.target)
            if observed is None:
                observed = result
            self._record_tool_call_with_name(project_id, challenge_id, phase, tool_name, result)
            flag_result = self._validate_flag_candidate(project_id, challenge_id, result)
            if flag_result and flag_result.get("accepted"):
                flag = flag_result.get("flag")
                action_target = result.target
                break

        writeup_response = self.client.get(f"/projects/{project_id}/challenges/{challenge_id}/writeup")
        if writeup_response.status_code != 200:
            raise RuntimeError(f"GET writeup failed: {writeup_response.status_code} {writeup_response.text}")
        if observed is None:
            raise RuntimeError("baseline validator did not execute any tool call")

        return OodaRunResult(
            project_id=project_id,
            challenge_id=challenge_id,
            observed_target=observed.target,
            action_target=action_target,
            flag=flag,
            writeup=writeup_response.text,
            visited_targets=tuple(visited),
        )

    def _record_tool_call_with_name(
        self,
        project_id: str,
        challenge_id: str,
        phase: str,
        tool_name: str,
        result: FetchResult,
    ) -> None:
        self._post_json(
            f"/projects/{project_id}/challenges/{challenge_id}/tool-calls",
            {
                "phase": phase,
                "tool_name": tool_name,
                "target": result.target,
                "status": result.status,
                "summary": result.summary,
            },
        )
