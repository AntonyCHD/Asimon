from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

from fastapi.testclient import TestClient

from cairn.ctf.demo_target import DemoTarget
from cairn.ctf.models import ChallengeBudget, ChallengeSpec
from cairn.ctf.runner import SimpleOodaRunner
from cairn.server import db
from cairn.server.app import app


@dataclass(frozen=True)
class SmokeResult:
    project_id: str
    challenge_id: str
    flag: str
    writeup: str
    target_url: str


def run_local_smoke(db_path: Path | None = None) -> SmokeResult:
    """Run a deterministic local CTF-agent flow without external network or LLM calls."""

    if db_path is None:
        with tempfile.TemporaryDirectory() as tmp:
            return _run(Path(tmp) / "cairn-smoke.db")
    return _run(db_path)


def _run(db_path: Path) -> SmokeResult:
    db.configure(db_path, force=True)
    with DemoTarget() as target, TestClient(app) as client:
        target_url = target.base_url
        project = _post_json(
            client,
            "/projects",
            {
                "title": "local smoke ctf",
                "origin": f"Target is {target_url}",
                "goal": "Find flag{...} and export a reproducible writeup",
            },
        )
        project_id = project["project"]["id"]
        challenge = _post_json(
            client,
            f"/projects/{project_id}/challenges",
            {
                "target_url": target_url,
                "goal": "Find the demo flag from the local smoke challenge",
                "budget": {"max_rounds": 2, "max_tool_calls": 4, "max_seconds": 30},
            },
        )
        challenge_id = challenge["id"]
        spec = ChallengeSpec(
            title="local smoke ctf",
            target_url=target_url,
            goal="Find the demo flag from the local smoke challenge",
            budget=ChallengeBudget(max_rounds=2, max_tool_calls=4, max_seconds=30),
        )

        result = SimpleOodaRunner(client).run(project_id, challenge_id, spec)
        return SmokeResult(
            project_id=project_id,
            challenge_id=challenge_id,
            flag=result.flag or "",
            writeup=result.writeup,
            target_url=target_url,
        )


def _post_json(client: TestClient, path: str, payload: dict) -> dict:
    response = client.post(path, json=payload)
    if response.status_code >= 400:
        raise RuntimeError(f"POST {path} failed: {response.status_code} {response.text}")
    return response.json()


def main() -> None:
    result = run_local_smoke()
    print(format_smoke_result(result))


def format_smoke_result(result: SmokeResult) -> str:
    return "\n".join(
        [
            f"project={result.project_id}",
            f"challenge={result.challenge_id}",
            f"target={result.target_url}",
            f"flag={result.flag}",
            result.writeup.rstrip(),
        ],
    )


if __name__ == "__main__":
    main()
