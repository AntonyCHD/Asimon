from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

from fastapi.testclient import TestClient

from asimon.ctf.demo_target import DemoTarget, demo_scenarios
from asimon.ctf.models import ChallengeBudget, ChallengeSpec
from asimon.ctf.baseline import BaselineOodaValidator
from asimon.server import db
from asimon.server.app import app


@dataclass(frozen=True)
class SmokeResult:
    project_id: str
    challenge_id: str
    flag: str
    writeup: str
    target_url: str
    scenario_id: str = "legacy"
    visited_targets: tuple[str, ...] = ()


def run_local_smoke(db_path: Path | None = None) -> SmokeResult:
    """Run a deterministic local CTF-agent flow without external network or LLM calls."""

    if db_path is None:
        with tempfile.TemporaryDirectory() as tmp:
            return _run(Path(tmp) / "asimon-smoke.db")
    return _run(db_path)


def run_demo_scenario(scenario_id: str, db_path: Path | None = None) -> SmokeResult:
    scenarios = demo_scenarios()
    if scenario_id not in scenarios:
        raise RuntimeError(f"unknown demo scenario: {scenario_id}")
    if db_path is None:
        with tempfile.TemporaryDirectory() as tmp:
            return _run_scenario(scenario_id, Path(tmp) / "asimon-scenario.db")
    return _run_scenario(scenario_id, db_path)


def run_all_demo_scenarios() -> list[SmokeResult]:
    return [run_demo_scenario(scenario_id) for scenario_id in demo_scenarios()]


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

        result = BaselineOodaValidator(client).run(project_id, challenge_id, spec)
        return SmokeResult(
            project_id=project_id,
            challenge_id=challenge_id,
            flag=result.flag or "",
            writeup=result.writeup,
            target_url=target_url,
            visited_targets=result.visited_targets,
        )


def _run_scenario(scenario_id: str, db_path: Path) -> SmokeResult:
    scenario = demo_scenarios()[scenario_id]
    db.configure(db_path, force=True)
    with DemoTarget(scenario=scenario) as target, TestClient(app) as client:
        target_url = target.base_url
        project = _post_json(
            client,
            "/projects",
            {
                "title": scenario.title,
                "origin": f"Target is {target_url}",
                "goal": scenario.goal,
            },
        )
        project_id = project["project"]["id"]
        challenge = _post_json(
            client,
            f"/projects/{project_id}/challenges",
            {
                "target_url": target_url,
                "goal": scenario.goal,
                "budget": {"max_rounds": 8, "max_tool_calls": 8, "max_seconds": 60},
            },
        )
        challenge_id = challenge["id"]
        spec = ChallengeSpec(
            title=scenario.title,
            target_url=target_url,
            goal=scenario.goal,
            budget=ChallengeBudget(max_rounds=8, max_tool_calls=8, max_seconds=60),
        )

        result = BaselineOodaValidator(client).run(project_id, challenge_id, spec)
        return SmokeResult(
            project_id=project_id,
            challenge_id=challenge_id,
            flag=result.flag or "",
            writeup=result.writeup,
            target_url=target_url,
            scenario_id=scenario_id,
            visited_targets=result.visited_targets,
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
            f"scenario={result.scenario_id}",
            f"project={result.project_id}",
            f"challenge={result.challenge_id}",
            f"target={result.target_url}",
            f"visited={','.join(result.visited_targets)}",
            f"flag={result.flag}",
            result.writeup.rstrip(),
        ],
    )


if __name__ == "__main__":
    main()
