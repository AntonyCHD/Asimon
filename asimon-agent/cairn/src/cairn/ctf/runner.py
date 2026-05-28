from __future__ import annotations

from dataclasses import dataclass

from fastapi.testclient import TestClient

from cairn.ctf.models import ChallengeSpec
from cairn.ctf.tools import FetchResult, fetch_page


@dataclass(frozen=True)
class OodaRunResult:
    project_id: str
    challenge_id: str
    observed_target: str
    action_target: str
    flag: str | None
    writeup: str


class SimpleOodaRunner:
    """A deterministic baseline OODA runner for local Web CTF smoke validation."""

    def __init__(self, client: TestClient) -> None:
        self.client = client

    def run(self, project_id: str, challenge_id: str, spec: ChallengeSpec) -> OodaRunResult:
        observed = fetch_page(spec, "/")
        self._record_tool_call(project_id, challenge_id, "observe", observed)

        action_target = self._decide_next_target(observed)
        acted = fetch_page(spec, action_target)
        self._record_tool_call(project_id, challenge_id, "act", acted)

        flag_result = self._post_json(
            f"/projects/{project_id}/challenges/{challenge_id}/flag-results",
            {"content": acted.body, "source": action_target},
        )
        writeup_response = self.client.get(f"/projects/{project_id}/challenges/{challenge_id}/writeup")
        if writeup_response.status_code != 200:
            raise RuntimeError(f"GET writeup failed: {writeup_response.status_code} {writeup_response.text}")

        return OodaRunResult(
            project_id=project_id,
            challenge_id=challenge_id,
            observed_target=observed.target,
            action_target=action_target,
            flag=flag_result.get("flag"),
            writeup=writeup_response.text,
        )

    def _decide_next_target(self, observed: FetchResult) -> str:
        if 'href="/flag"' in observed.body or "href='/flag'" in observed.body:
            return "/flag"
        return "/flag"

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

    def _post_json(self, path: str, payload: dict) -> dict:
        response = self.client.post(path, json=payload)
        if response.status_code >= 400:
            raise RuntimeError(f"POST {path} failed: {response.status_code} {response.text}")
        return response.json()
