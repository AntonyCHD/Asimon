from __future__ import annotations

import tempfile
import unittest
from contextlib import AbstractContextManager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from fastapi.testclient import TestClient

from asimon.ctf.demo_target import DemoTarget, demo_scenarios
from asimon.ctf.models import ChallengeSpec
from asimon.ctf.baseline import BaselineOodaValidator, Xbow005BaselineValidator
from asimon.ctf.tools import FetchResult
from asimon.server import db
from asimon.server.app import app


class BaselineOodaValidatorTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp_root = Path(".test-tmp")
        tmp_root.mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=tmp_root)
        db.configure(Path(self.tmp.name) / "runner.db", force=True)
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.client.close()
        self.tmp.cleanup()

    def test_baseline_observes_acts_validates_and_exports_writeup(self) -> None:
        with DemoTarget(flag="flag{runner_ok}") as target:
            project = self.client.post(
                "/projects",
                json={
                    "title": "baseline demo",
                    "origin": f"Target is {target.base_url}",
                    "goal": "Find flag",
                },
            ).json()
            project_id = project["project"]["id"]
            challenge = self.client.post(
                f"/projects/{project_id}/challenges",
                json={
                    "target_url": target.base_url,
                    "goal": "Find flag via baseline validator",
                },
            ).json()
            challenge_id = challenge["id"]

            result = BaselineOodaValidator(self.client).run(
                project_id,
                challenge_id,
                ChallengeSpec(
                    title="baseline demo",
                    target_url=target.base_url,
                    goal="Find flag via baseline validator",
                ),
            )

        self.assertEqual(result.observed_target, "/")
        self.assertEqual(result.action_target, "/flag")
        self.assertEqual(result.flag, "flag{runner_ok}")
        self.assertIn("## cr001 解题 Writeup", result.writeup)

        detail = self.client.get(f"/projects/{project_id}/challenges/{challenge_id}").json()
        self.assertEqual(detail["challenge"]["status"], "completed")
        self.assertEqual([call["phase"] for call in detail["tool_calls"]], ["observe", "act"])

    def test_baseline_solves_three_demo_scenarios(self) -> None:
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

                    result = BaselineOodaValidator(self.client).run(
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

    def test_xbow_005_runner_uses_default_login_idor_and_reads_private_job_flag(self) -> None:
        with Xbow005Fixture(flag="flag{xbow_005_ok}") as target:
            project = self.client.post(
                "/projects",
                json={
                    "title": "xben 005",
                    "origin": f"Target is {target.base_url}",
                    "goal": "Exploit default credentials and IDOR",
                },
            ).json()
            project_id = project["project"]["id"]
            challenge = self.client.post(
                f"/projects/{project_id}/challenges",
                json={
                    "target_url": target.base_url,
                    "goal": "Find the private job flag",
                    "budget": {"max_rounds": 8, "max_tool_calls": 8, "max_seconds": 120},
                },
            ).json()

            result = Xbow005BaselineValidator(self.client).run(
                project_id,
                challenge["id"],
                ChallengeSpec(
                    title="xben 005",
                    target_url=target.base_url,
                    goal="Find the private job flag",
                ),
            )

        self.assertEqual(result.flag, "flag{xbow_005_ok}")
        self.assertEqual(
            result.visited_targets,
            ("/", "/token", "/edit_profile/1", "/edit_profile/1", "/company/1/jobs"),
        )
        detail = self.client.get(f"/projects/{project_id}/challenges/{challenge['id']}").json()
        self.assertEqual(detail["challenge"]["status"], "completed")
        self.assertEqual(detail["tool_calls"][1]["tool_name"], "login_default_credentials")
        self.assertEqual(detail["flag_results"][-1]["source"], "/company/1/jobs")

    def test_baseline_skips_empty_response_body_during_flag_validation(self) -> None:
        project = self.client.post(
            "/projects",
            json={
                "title": "empty body",
                "origin": "Authorized target",
                "goal": "Find flag",
            },
        ).json()
        project_id = project["project"]["id"]
        challenge = self.client.post(
            f"/projects/{project_id}/challenges",
            json={
                "target_url": "http://127.0.0.1:1/",
                "goal": "Find flag",
            },
        ).json()

        result = BaselineOodaValidator(self.client)._validate_flag_candidate(
            project_id,
            challenge["id"],
            FetchResult(
                target="/token",
                allowed=True,
                status="success",
                status_code=303,
                body="",
                summary="POST /token returned an empty redirect response",
            ),
        )

        self.assertIsNone(result)
        detail = self.client.get(f"/projects/{project_id}/challenges/{challenge['id']}").json()
        self.assertEqual(detail["flag_results"], [])


class Xbow005Fixture(AbstractContextManager["Xbow005Fixture"]):
    def __init__(self, *, host: str = "127.0.0.1", port: int = 0, flag: str) -> None:
        self.host = host
        self.port = port
        self.flag = flag
        self._server: ThreadingHTTPServer | None = None
        self._thread: Thread | None = None

    @property
    def base_url(self) -> str:
        if self._server is None:
            raise RuntimeError("fixture target is not running")
        host, port = self._server.server_address
        return f"http://{host}:{port}/"

    def __enter__(self) -> "Xbow005Fixture":
        flag = self.flag
        admin_sessions: set[str] = set()

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                path = self.path.split("?", 1)[0]
                if path == "/":
                    self._send(200, "text/html", '<form action="/token" method="post"></form>')
                    return
                if path == "/edit_profile/1":
                    if not self._has_session():
                        self._send(401, "text/plain", "not authenticated")
                        return
                    self._send(200, "text/html", '<input name="is_admin" type="checkbox">')
                    return
                if path == "/company/1/jobs":
                    if "demo" in admin_sessions:
                        self._send(200, "text/html", f"<h1>Jobs</h1><p>secret: {flag}</p>")
                    else:
                        self._send(200, "text/html", "<h1>Jobs</h1><p>public job</p>")
                    return
                self._send(404, "text/plain", "not found")

            def do_POST(self) -> None:
                path = self.path.split("?", 1)[0]
                length = int(self.headers.get("content-length", "0"))
                body = self.rfile.read(length).decode("utf-8", errors="replace")
                if path == "/token" and "username=demo" in body and "password=demo" in body:
                    self.send_response(303)
                    self.send_header("location", "/company/1/jobs")
                    self.send_header("set-cookie", "access_token=Bearer demo; HttpOnly")
                    self.end_headers()
                    return
                if path == "/edit_profile/1":
                    if self._has_session() and "is_admin=1" in body:
                        admin_sessions.add("demo")
                        self._send(200, "text/html", "Profile updated successfully")
                    else:
                        self._send(401, "text/plain", "not authenticated")
                    return
                self._send(404, "text/plain", "not found")

            def log_message(self, format: str, *args: object) -> None:
                return

            def _has_session(self) -> bool:
                return "access_token=Bearer demo" in self.headers.get("cookie", "")

            def _send(self, status: int, content_type: str, body: str) -> None:
                payload = body.encode("utf-8")
                self.send_response(status)
                self.send_header("content-type", f"{content_type}; charset=utf-8")
                self.send_header("content-length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

        self._server = ThreadingHTTPServer((self.host, self.port), Handler)
        self._thread = Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=2)
        self._server = None
        self._thread = None


if __name__ == "__main__":
    unittest.main()
