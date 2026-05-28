from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from cairn.ctf.demo_target import DemoTarget, demo_scenarios
from cairn.ctf.models import ChallengeSpec
from cairn.ctf.runner import SimpleOodaRunner
from cairn.server import db
from cairn.server.app import app


class SimpleOodaRunnerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        db.configure(Path(self.tmp.name) / "runner.db", force=True)
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.client.close()
        self.tmp.cleanup()

    def test_runner_observes_acts_validates_and_exports_writeup(self) -> None:
        with DemoTarget(flag="flag{runner_ok}") as target:
            project = self.client.post(
                "/projects",
                json={
                    "title": "runner demo",
                    "origin": f"Target is {target.base_url}",
                    "goal": "Find flag",
                },
            ).json()
            project_id = project["project"]["id"]
            challenge = self.client.post(
                f"/projects/{project_id}/challenges",
                json={
                    "target_url": target.base_url,
                    "goal": "Find flag via runner",
                },
            ).json()
            challenge_id = challenge["id"]

            result = SimpleOodaRunner(self.client).run(
                project_id,
                challenge_id,
                ChallengeSpec(
                    title="runner demo",
                    target_url=target.base_url,
                    goal="Find flag via runner",
                ),
            )

        self.assertEqual(result.observed_target, "/")
        self.assertEqual(result.action_target, "/flag")
        self.assertEqual(result.flag, "flag{runner_ok}")
        self.assertIn("## cr001 解题 Writeup", result.writeup)

        detail = self.client.get(f"/projects/{project_id}/challenges/{challenge_id}").json()
        self.assertEqual(detail["challenge"]["status"], "completed")
        self.assertEqual([call["phase"] for call in detail["tool_calls"]], ["observe", "act"])

    def test_runner_solves_three_demo_scenarios(self) -> None:
        expected_paths = {
            "direct": ("/", "/flag"),
            "robots": ("/", "/robots.txt", "/admin/flag"),
            "source_hint": ("/", "/source.txt", "/debug/flag"),
        }

        for scenario_id, scenario in demo_scenarios().items():
            with self.subTest(scenario=scenario_id):
                with DemoTarget(scenario=scenario) as target:
                    project = self.client.post(
                        "/projects",
                        json={
                            "title": scenario.title,
                            "origin": f"Target is {target.base_url}",
                            "goal": scenario.goal,
                        },
                    ).json()
                    project_id = project["project"]["id"]
                    challenge = self.client.post(
                        f"/projects/{project_id}/challenges",
                        json={
                            "target_url": target.base_url,
                            "goal": scenario.goal,
                            "budget": {"max_rounds": 8, "max_tool_calls": 8, "max_seconds": 300},
                        },
                    ).json()

                    result = SimpleOodaRunner(self.client).run(
                        project_id,
                        challenge["id"],
                        ChallengeSpec(
                            title=scenario.title,
                            target_url=target.base_url,
                            goal=scenario.goal,
                        ),
                    )

                self.assertEqual(result.visited_targets, expected_paths[scenario_id])
                self.assertIsNotNone(result.flag)
                self.assertIn(scenario_id, result.flag or "")
                self.assertIn("成功获取 flag", result.writeup)


if __name__ == "__main__":
    unittest.main()
