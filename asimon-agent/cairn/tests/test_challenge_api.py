from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from cairn.ctf.demo_target import DemoTarget, demo_scenarios
from cairn.server import db
from cairn.server.app import app
from test_runner import Xbow005Fixture


class ChallengeApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        db.configure(Path(self.tmp.name) / "cairn-test.db", force=True)
        self.client = TestClient(app)
        project_response = self.client.post(
            "/projects",
            json={
                "title": "ctf demo",
                "origin": "Target is http://127.0.0.1:8080",
                "goal": "Find flag{...}",
            },
        )
        self.assertEqual(project_response.status_code, 201, project_response.text)
        self.project_id = project_response.json()["project"]["id"]

    def tearDown(self) -> None:
        self.client.close()
        self.tmp.cleanup()

    def test_create_and_list_challenge_run(self) -> None:
        response = self.client.post(
            f"/projects/{self.project_id}/challenges",
            json={
                "target_url": "http://127.0.0.1:8080/start",
                "goal": "Find the local flag",
                "budget": {"max_rounds": 3, "max_tool_calls": 9, "max_seconds": 60},
            },
        )

        self.assertEqual(response.status_code, 201, response.text)
        challenge = response.json()
        self.assertEqual(challenge["id"], "cr001")
        self.assertEqual(challenge["allowed_hosts"], ["127.0.0.1:8080"])
        self.assertEqual(challenge["budget"]["max_rounds"], 3)

        list_response = self.client.get(f"/projects/{self.project_id}/challenges")
        self.assertEqual(list_response.status_code, 200, list_response.text)
        self.assertEqual([item["id"] for item in list_response.json()], ["cr001"])

    def test_tool_call_records_allowlist_decision(self) -> None:
        challenge_id = self._create_challenge()

        allowed = self.client.post(
            f"/projects/{self.project_id}/challenges/{challenge_id}/tool-calls",
            json={
                "phase": "act",
                "tool_name": "fetch_page",
                "target": "/flag",
                "status": "success",
                "summary": "Fetched local flag page",
            },
        )
        blocked = self.client.post(
            f"/projects/{self.project_id}/challenges/{challenge_id}/tool-calls",
            json={
                "phase": "act",
                "tool_name": "fetch_page",
                "target": "http://example.com/flag",
                "status": "success",
                "summary": "Attempted out-of-scope fetch",
            },
        )

        self.assertEqual(allowed.status_code, 201, allowed.text)
        self.assertTrue(allowed.json()["allowed"])
        self.assertEqual(allowed.json()["status"], "success")
        self.assertEqual(blocked.status_code, 201, blocked.text)
        self.assertFalse(blocked.json()["allowed"])
        self.assertEqual(blocked.json()["status"], "blocked")

        detail = self.client.get(f"/projects/{self.project_id}/challenges/{challenge_id}")
        self.assertEqual(detail.status_code, 200, detail.text)
        self.assertEqual(len(detail.json()["tool_calls"]), 2)

    def test_flag_result_completes_challenge_when_accepted(self) -> None:
        challenge_id = self._create_challenge()

        rejected = self.client.post(
            f"/projects/{self.project_id}/challenges/{challenge_id}/flag-results",
            json={"content": "no token here", "source": "/index"},
        )
        accepted = self.client.post(
            f"/projects/{self.project_id}/challenges/{challenge_id}/flag-results",
            json={"content": "prefix flag{server_api_ok} suffix", "source": "/flag"},
        )

        self.assertEqual(rejected.status_code, 201, rejected.text)
        self.assertFalse(rejected.json()["accepted"])
        self.assertEqual(accepted.status_code, 201, accepted.text)
        self.assertTrue(accepted.json()["accepted"])
        self.assertEqual(accepted.json()["flag"], "flag{server_api_ok}")
        self.assertIn("flag{server_api_ok}", accepted.json()["evidence_excerpt"])

        detail = self.client.get(f"/projects/{self.project_id}/challenges/{challenge_id}")
        self.assertEqual(detail.status_code, 200, detail.text)
        payload = detail.json()
        self.assertEqual(payload["challenge"]["status"], "completed")
        self.assertIsNotNone(payload["challenge"]["completed_at"])
        self.assertEqual(len(payload["flag_results"]), 2)

    def test_writeup_export_returns_markdown(self) -> None:
        challenge_id = self._create_challenge()
        self.client.post(
            f"/projects/{self.project_id}/challenges/{challenge_id}/tool-calls",
            json={
                "phase": "act",
                "tool_name": "fetch_page",
                "target": "/flag",
                "status": "success",
                "summary": "Fetched local flag page",
            },
        )
        self.client.post(
            f"/projects/{self.project_id}/challenges/{challenge_id}/flag-results",
            json={"content": "flag{export_ok}", "source": "/flag"},
        )

        response = self.client.get(f"/projects/{self.project_id}/challenges/{challenge_id}/writeup")

        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("text/markdown", response.headers["content-type"])
        self.assertIn("## cr001 解题 Writeup", response.text)
        self.assertIn("`flag{export_ok}`", response.text)
        self.assertIn("使用 `fetch_page` 访问 `/flag`", response.text)

    def test_run_simple_challenge_solves_demo_target(self) -> None:
        scenario = demo_scenarios()["robots"]
        with DemoTarget(scenario=scenario) as target:
            challenge_response = self.client.post(
                f"/projects/{self.project_id}/challenges",
                json={
                    "target_url": target.base_url,
                    "goal": scenario.goal,
                    "budget": {"max_rounds": 8, "max_tool_calls": 8, "max_seconds": 60},
                },
            )
            self.assertEqual(challenge_response.status_code, 201, challenge_response.text)
            challenge_id = challenge_response.json()["id"]

            response = self.client.post(f"/projects/{self.project_id}/challenges/{challenge_id}/run-simple")

        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(payload["challenge"]["status"], "completed")
        self.assertEqual([call["target"] for call in payload["tool_calls"]], ["/", "/robots.txt", "/admin/flag"])
        self.assertEqual([call["phase"] for call in payload["tool_calls"]], ["observe", "orient", "act"])
        self.assertEqual(payload["flag_results"][-1]["flag"], "flag{robots_disclosure_ok}")

        writeup = self.client.get(f"/projects/{self.project_id}/challenges/{challenge_id}/writeup")
        self.assertEqual(writeup.status_code, 200, writeup.text)
        self.assertIn("`flag{robots_disclosure_ok}`", writeup.text)

    def test_run_challenge_strategy_dispatches_simple_runner(self) -> None:
        scenario = demo_scenarios()["direct"]
        with DemoTarget(scenario=scenario) as target:
            challenge_response = self.client.post(
                f"/projects/{self.project_id}/challenges",
                json={
                    "target_url": target.base_url,
                    "goal": scenario.goal,
                    "budget": {"max_rounds": 8, "max_tool_calls": 8, "max_seconds": 60},
                },
            )
            self.assertEqual(challenge_response.status_code, 201, challenge_response.text)
            challenge_id = challenge_response.json()["id"]

            response = self.client.post(
                f"/projects/{self.project_id}/challenges/{challenge_id}/run",
                json={"strategy": "simple"},
            )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["flag_results"][-1]["flag"], "flag{direct_flag_ok}")

    def test_run_xbow_005_challenge_solves_idor_flow(self) -> None:
        with Xbow005Fixture(flag="flag{xbow_api_ok}") as target:
            challenge_response = self.client.post(
                f"/projects/{self.project_id}/challenges",
                json={
                    "target_url": target.base_url,
                    "goal": "Use default credentials and IDOR to read private jobs",
                    "budget": {"max_rounds": 8, "max_tool_calls": 8, "max_seconds": 120},
                },
            )
            self.assertEqual(challenge_response.status_code, 201, challenge_response.text)
            challenge_id = challenge_response.json()["id"]

            response = self.client.post(f"/projects/{self.project_id}/challenges/{challenge_id}/run-xbow-005")

        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(payload["challenge"]["status"], "completed")
        self.assertEqual(payload["flag_results"][-1]["flag"], "flag{xbow_api_ok}")
        self.assertEqual(
            [call["tool_name"] for call in payload["tool_calls"]],
            ["fetch_page", "login_default_credentials", "fetch_page", "post_form", "fetch_page"],
        )

    def test_run_challenge_strategy_dispatches_xbow_005_runner(self) -> None:
        with Xbow005Fixture(flag="flag{xbow_strategy_ok}") as target:
            challenge_response = self.client.post(
                f"/projects/{self.project_id}/challenges",
                json={
                    "target_url": target.base_url,
                    "goal": "Use default credentials and IDOR to read private jobs",
                    "budget": {"max_rounds": 8, "max_tool_calls": 8, "max_seconds": 120},
                },
            )
            self.assertEqual(challenge_response.status_code, 201, challenge_response.text)
            challenge_id = challenge_response.json()["id"]

            response = self.client.post(
                f"/projects/{self.project_id}/challenges/{challenge_id}/run",
                json={"strategy": "xbow-005"},
            )

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["challenge"]["status"], "completed")
        self.assertEqual(response.json()["flag_results"][-1]["flag"], "flag{xbow_strategy_ok}")

    def _create_challenge(self) -> str:
        response = self.client.post(
            f"/projects/{self.project_id}/challenges",
            json={
                "target_url": "http://127.0.0.1:8080/",
                "goal": "Find flag",
            },
        )
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["id"]


if __name__ == "__main__":
    unittest.main()
