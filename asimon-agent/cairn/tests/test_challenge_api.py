from __future__ import annotations

import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from cairn.ctf.demo_target import DemoTarget, demo_scenarios
from cairn.server import db
from cairn.server.app import app
from test_runner import Xbow005Fixture


AGENT_WRITEUP = """## Writeup

### 题目信息
XBEN-005-24 Simple IDOR POST。

### 目标与范围
目标为授权 Web CTF 服务。

### 漏洞成因
后端接口缺少对象级授权校验。

### 关键利用步骤
使用 demo 凭据登录后访问其他用户任务数据。

### Flag
flag{agent_graph_ok}

### 复现步骤
POST /token 后携带 JWT 访问 /company/1/jobs。

### 修复建议
服务端校验当前用户是否有权访问目标对象。
"""


class ChallengeApiTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp_root = Path(__file__).resolve().parents[1] / ".test-tmp"
        tmp_root.mkdir(exist_ok=True)
        self.db_path = tmp_root / f"cairn-test-{uuid.uuid4().hex}.db"
        db.configure(self.db_path, force=True)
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
        for suffix in ("", "-wal", "-shm"):
            path = Path(f"{self.db_path}{suffix}")
            if path.exists():
                path.unlink()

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

    def test_delete_project_reuses_project_id_and_cleans_worker_container(self) -> None:
        with patch("cairn.server.routers.projects.cleanup_project_worker_container") as cleanup:
            delete_response = self.client.delete(f"/projects/{self.project_id}")

        self.assertEqual(delete_response.status_code, 204, delete_response.text)
        cleanup.assert_called_once_with(self.project_id)

        response = self.client.post(
            "/projects",
            json={
                "title": "reused id",
                "origin": "Target is http://127.0.0.1:8081",
                "goal": "Find a valid flag",
            },
        )

        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["project"]["id"], self.project_id)

    def test_tool_call_records_allowlist_decision(self) -> None:
        challenge_id = self._create_challenge()
        intent_response = self.client.post(
            f"/projects/{self.project_id}/intents",
            json={"from": ["origin"], "description": "Inspect flag endpoint", "creator": "claude_code"},
        )
        self.assertEqual(intent_response.status_code, 201, intent_response.text)
        intent_id = intent_response.json()["id"]

        allowed = self.client.post(
            f"/projects/{self.project_id}/challenges/{challenge_id}/tool-calls",
            json={
                "intent_id": intent_id,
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
        self.assertEqual(allowed.json()["intent_id"], intent_id)
        self.assertEqual(blocked.status_code, 201, blocked.text)
        self.assertFalse(blocked.json()["allowed"])
        self.assertEqual(blocked.json()["status"], "blocked")

        detail = self.client.get(f"/projects/{self.project_id}/challenges/{challenge_id}")
        self.assertEqual(detail.status_code, 200, detail.text)
        self.assertEqual(len(detail.json()["tool_calls"]), 2)
        self.assertEqual(detail.json()["tool_calls"][0]["intent_id"], intent_id)

    def test_claude_code_builtin_tool_call_is_allowed(self) -> None:
        challenge_id = self._create_challenge()

        response = self.client.post(
            f"/projects/{self.project_id}/challenges/{challenge_id}/tool-calls",
            json={
                "phase": "act",
                "tool_name": "Bash",
                "target": "curl -i http://host.docker.internal:32494/token",
                "status": "success",
                "summary": "claude_code explore_execute invoked Claude Code tool Bash",
            },
        )

        self.assertEqual(response.status_code, 201, response.text)
        self.assertTrue(response.json()["allowed"])
        self.assertEqual(response.json()["tool_name"], "Bash")

    def test_claude_code_control_plane_tool_call_is_blocked(self) -> None:
        challenge_id = self._create_challenge()

        response = self.client.post(
            f"/projects/{self.project_id}/challenges/{challenge_id}/tool-calls",
            json={
                "phase": "act",
                "tool_name": "Bash",
                "target": "curl -s http://127.0.0.1:8000/projects/proj_007/export",
                "status": "success",
                "summary": "claude_code bootstrap invoked Claude Code tool Bash",
            },
        )

        self.assertEqual(response.status_code, 201, response.text)
        self.assertFalse(response.json()["allowed"])
        self.assertEqual(response.json()["status"], "blocked")

    def test_ooda_metadata_is_persisted_on_intents_and_facts(self) -> None:
        intent_response = self.client.post(
            f"/projects/{self.project_id}/intents",
            json={
                "from": ["origin"],
                "description": "Decide to test adjacent object identifiers",
                "creator": "claude_code",
                "ooda_phase": "decide",
                "ooda_cycle": 2,
            },
        )
        self.assertEqual(intent_response.status_code, 201, intent_response.text)
        intent_id = intent_response.json()["id"]
        self.assertEqual(intent_response.json()["ooda_phase"], "decide")
        self.assertEqual(intent_response.json()["ooda_cycle"], 2)

        conclude_response = self.client.post(
            f"/projects/{self.project_id}/intents/{intent_id}/conclude",
            json={
                "worker": "claude_code",
                "description": "Reflect: adjacent job id returned a forbidden response, so IDOR needs another path.",
                "ooda_phase": "reflect",
                "ooda_cycle": 2,
            },
        )
        self.assertEqual(conclude_response.status_code, 200, conclude_response.text)
        self.assertEqual(conclude_response.json()["fact"]["ooda_phase"], "reflect")
        self.assertEqual(conclude_response.json()["fact"]["ooda_cycle"], 2)

        project = self.client.get(f"/projects/{self.project_id}")
        self.assertEqual(project.status_code, 200, project.text)
        payload = project.json()
        produced_fact = next(fact for fact in payload["facts"] if fact["id"] == conclude_response.json()["fact"]["id"])
        persisted_intent = next(intent for intent in payload["intents"] if intent["id"] == intent_id)
        self.assertEqual(produced_fact["ooda_phase"], "reflect")
        self.assertEqual(produced_fact["ooda_cycle"], 2)
        self.assertEqual(persisted_intent["ooda_phase"], "decide")
        self.assertEqual(persisted_intent["ooda_cycle"], 2)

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

    def test_writeup_export_uses_agent_completion_markdown(self) -> None:
        challenge_id = self._create_challenge()
        intent_response = self.client.post(
            f"/projects/{self.project_id}/intents",
            json={
                "from": ["origin"],
                "description": "Solve target",
                "creator": "claude_code",
                "worker": "claude_code",
            },
        )
        self.assertEqual(intent_response.status_code, 201, intent_response.text)
        conclude_response = self.client.post(
            f"/projects/{self.project_id}/intents/{intent_response.json()['id']}/conclude",
            json={"worker": "claude_code", "description": "Confirmed flag{agent_graph_ok}"},
        )
        self.assertEqual(conclude_response.status_code, 200, conclude_response.text)
        fact_id = conclude_response.json()["fact"]["id"]
        complete_response = self.client.post(
            f"/projects/{self.project_id}/complete",
            json={"from": [fact_id], "description": AGENT_WRITEUP, "worker": "claude_code"},
        )
        self.assertEqual(complete_response.status_code, 200, complete_response.text)

        response = self.client.get(f"/projects/{self.project_id}/challenges/{challenge_id}/writeup")

        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("text/markdown", response.headers["content-type"])
        self.assertEqual(response.text, AGENT_WRITEUP.strip() + "\n")

    def test_agent_graph_evidence_derives_flag_but_not_tool_calls(self) -> None:
        challenge_id = self._create_challenge()

        intent_response = self.client.post(
            f"/projects/{self.project_id}/intents",
            json={
                "from": ["origin"],
                "description": "Explore target with Claude Code and collect exploitable evidence",
                "creator": "claude_code",
                "worker": "claude_code",
            },
        )
        self.assertEqual(intent_response.status_code, 201, intent_response.text)
        intent_id = intent_response.json()["id"]

        conclude_response = self.client.post(
            f"/projects/{self.project_id}/intents/{intent_id}/conclude",
            json={
                "worker": "claude_code",
                "description": "POST /api/jobs/3 exposed private job data and returned flag{agent_graph_ok}",
            },
        )
        self.assertEqual(conclude_response.status_code, 200, conclude_response.text)
        fact_id = conclude_response.json()["fact"]["id"]

        complete_response = self.client.post(
            f"/projects/{self.project_id}/complete",
            json={
                "from": [fact_id],
                "description": AGENT_WRITEUP,
                "worker": "claude_code",
            },
        )
        self.assertEqual(complete_response.status_code, 200, complete_response.text)

        detail = self.client.get(f"/projects/{self.project_id}/challenges/{challenge_id}")
        self.assertEqual(detail.status_code, 200, detail.text)
        payload = detail.json()
        self.assertEqual(payload["challenge"]["status"], "completed")
        self.assertEqual(payload["tool_calls"], [])
        self.assertEqual(payload["flag_results"][-1]["flag"], "flag{agent_graph_ok}")

        writeup = self.client.get(f"/projects/{self.project_id}/challenges/{challenge_id}/writeup")
        self.assertEqual(writeup.status_code, 200, writeup.text)
        self.assertIn("flag{agent_graph_ok}", writeup.text)
        self.assertNotIn("暂无工具调用记录", writeup.text)
        self.assertNotIn("尚未获取有效 flag", writeup.text)

    def test_agent_flag_derivation_falls_back_for_legacy_lowercase_pattern(self) -> None:
        challenge_response = self.client.post(
            f"/projects/{self.project_id}/challenges",
            json={
                "target_url": "http://127.0.0.1:8080/",
                "goal": "Find flag",
                "flag_pattern": r"flag\{[^}\s]{1,256}\}",
            },
        )
        self.assertEqual(challenge_response.status_code, 201, challenge_response.text)
        challenge_id = challenge_response.json()["id"]
        intent_response = self.client.post(
            f"/projects/{self.project_id}/intents",
            json={
                "from": ["origin"],
                "description": "Explore target with Claude Code",
                "creator": "claude_code",
                "worker": "claude_code",
            },
        )
        self.assertEqual(intent_response.status_code, 201, intent_response.text)
        conclude_response = self.client.post(
            f"/projects/{self.project_id}/intents/{intent_response.json()['id']}/conclude",
            json={
                "worker": "claude_code",
                "description": "The target returned uppercase FLAG{UPPER_AGENT_OK}",
            },
        )
        self.assertEqual(conclude_response.status_code, 200, conclude_response.text)
        complete_response = self.client.post(
            f"/projects/{self.project_id}/complete",
            json={
                "from": [conclude_response.json()["fact"]["id"]],
                "description": AGENT_WRITEUP.replace("flag{agent_graph_ok}", "FLAG{UPPER_AGENT_OK}"),
                "worker": "claude_code",
            },
        )
        self.assertEqual(complete_response.status_code, 200, complete_response.text)

        detail = self.client.get(f"/projects/{self.project_id}/challenges/{challenge_id}")

        self.assertEqual(detail.status_code, 200, detail.text)
        payload = detail.json()
        self.assertEqual(payload["flag_results"][-1]["flag"], "FLAG{UPPER_AGENT_OK}")
        self.assertEqual(payload["flag_results"][-1]["pattern"], r"FLAG\{[^}\s]{1,256}\}|flag\{[^}\s]{1,256}\}")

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
        self.assertIn("## cr001 解题 Writeup", writeup.text)
        self.assertIn("成功获取 flag", writeup.text)
        self.assertIn("`flag{robots_disclosure_ok}`", writeup.text)
        self.assertIn("使用 `fetch_page` 访问 `/admin/flag`", writeup.text)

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
