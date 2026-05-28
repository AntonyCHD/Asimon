from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

from fastapi.testclient import TestClient

from cairn.server import db
from cairn.server.app import app


@dataclass(frozen=True)
class SmokeResult:
    project_id: str
    challenge_id: str
    flag: str
    writeup: str


def run_local_smoke(db_path: Path | None = None) -> SmokeResult:
    """Run a deterministic local CTF-agent flow without external network or LLM calls."""

    if db_path is None:
        with tempfile.TemporaryDirectory() as tmp:
            return _run(Path(tmp) / "cairn-smoke.db")
    return _run(db_path)


def _run(db_path: Path) -> SmokeResult:
    db.configure(db_path, force=True)
    with TestClient(app) as client:
        project = _post_json(
            client,
            "/projects",
            {
                "title": "local smoke ctf",
                "origin": "Target is http://127.0.0.1:18080",
                "goal": "Find flag{...} and export a reproducible writeup",
            },
        )
        project_id = project["project"]["id"]
        challenge = _post_json(
            client,
            f"/projects/{project_id}/challenges",
            {
                "target_url": "http://127.0.0.1:18080/",
                "goal": "Find the demo flag from the local smoke challenge",
                "budget": {"max_rounds": 2, "max_tool_calls": 4, "max_seconds": 30},
            },
        )
        challenge_id = challenge["id"]

        _post_json(
            client,
            f"/projects/{project_id}/challenges/{challenge_id}/tool-calls",
            {
                "phase": "observe",
                "tool_name": "fetch_page",
                "target": "/",
                "status": "success",
                "summary": "Observed a local demo page that links to /flag",
            },
        )
        _post_json(
            client,
            f"/projects/{project_id}/challenges/{challenge_id}/tool-calls",
            {
                "phase": "act",
                "tool_name": "fetch_page",
                "target": "/flag",
                "status": "success",
                "summary": "Fetched local flag endpoint and found the token",
            },
        )
        flag_result = _post_json(
            client,
            f"/projects/{project_id}/challenges/{challenge_id}/flag-results",
            {
                "content": "local smoke response: flag{local_smoke_ok}",
                "source": "/flag",
            },
        )
        response = client.get(f"/projects/{project_id}/challenges/{challenge_id}/writeup")
        if response.status_code != 200:
            raise RuntimeError(f"GET writeup failed: {response.status_code} {response.text}")
        return SmokeResult(
            project_id=project_id,
            challenge_id=challenge_id,
            flag=flag_result["flag"],
            writeup=response.text,
        )


def _post_json(client: TestClient, path: str, payload: dict) -> dict:
    response = client.post(path, json=payload)
    if response.status_code >= 400:
        raise RuntimeError(f"POST {path} failed: {response.status_code} {response.text}")
    return response.json()


def main() -> None:
    result = run_local_smoke()
    print(f"project={result.project_id}")
    print(f"challenge={result.challenge_id}")
    print(f"flag={result.flag}")
    print(result.writeup)


if __name__ == "__main__":
    main()
