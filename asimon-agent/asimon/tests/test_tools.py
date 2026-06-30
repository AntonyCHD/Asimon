from __future__ import annotations

import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
import unittest
from urllib.parse import parse_qs

from asimon.ctf.models import ChallengeSpec
from asimon.ctf.tools import HttpSession, fetch_page


def _host_docker_internal_resolves() -> bool:
    """Return True when host.docker.internal is resolvable (Docker Desktop)."""
    try:
        socket.getaddrinfo("host.docker.internal", 80)
        return True
    except socket.gaierror:
        return False


_DOCKER_HOST_AVAILABLE = _host_docker_internal_resolves()


class ToolAdapterTests(unittest.TestCase):
    @unittest.skipUnless(_DOCKER_HOST_AVAILABLE, "host.docker.internal not resolvable (Docker Desktop required)")
    def test_fetch_page_reads_authorized_target(self) -> None:
        with _HttpTarget(flag="flag{tool_ok}") as target:
            spec = ChallengeSpec(
                title="demo",
                target_url=target.base_url,
                goal="find flag",
            )

            home = fetch_page(spec, "/")
            flag = fetch_page(spec, "/flag")

        self.assertTrue(home.allowed)
        self.assertEqual(home.status, "success")
        self.assertEqual(home.status_code, 200)
        self.assertIn("/flag", home.body)
        self.assertTrue(flag.allowed)
        self.assertEqual(flag.status, "success")
        self.assertIn("flag{tool_ok}", flag.body)

    def test_fetch_page_blocks_out_of_scope_target_before_request(self) -> None:
        spec = ChallengeSpec(
            title="demo",
            target_url="http://127.0.0.1:1/",
            goal="find flag",
        )

        result = fetch_page(spec, "http://example.com/flag")

        self.assertFalse(result.allowed)
        self.assertEqual(result.status, "blocked")
        self.assertIsNone(result.status_code)
        self.assertEqual(result.body, "")

    @unittest.skipUnless(_DOCKER_HOST_AVAILABLE, "host.docker.internal not resolvable (Docker Desktop required)")
    def test_http_session_posts_form_and_keeps_cookie(self) -> None:
        with _HttpTarget(flag="flag{tool_ok}") as target:
            spec = ChallengeSpec(title="demo", target_url=target.base_url, goal="find flag")
            session = HttpSession(spec)

            posted = session.post_form("/echo", {"name": "demo"})
            cookie_check = session.get("/cookie-check")

        self.assertEqual(posted.status, "success")
        self.assertIn("name=demo", posted.body)
        self.assertEqual(cookie_check.status, "success")
        self.assertIn("session=ok", cookie_check.body)


class _HttpTarget:
    def __init__(self, flag: str) -> None:
        self.flag = flag
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _TargetHandler)
        self.server.flag = flag  # type: ignore[attr-defined]
        self.thread = Thread(target=self.server.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        host, port = self.server.server_address
        return f"http://{host}:{port}/"

    def __enter__(self) -> "_HttpTarget":
        self.thread.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)


class _TargetHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/":
            self._send(200, '<a href="/flag">flag</a>')
        elif self.path == "/flag":
            self._send(200, self.server.flag)  # type: ignore[attr-defined]
        elif self.path == "/cookie-check":
            cookie = self.headers.get("cookie", "")
            self._send(200, "session=ok" if "session=ok" in cookie else "missing")
        else:
            self._send(404, "not found")

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("content-length", "0"))
        payload = self.rfile.read(length).decode("utf-8")
        name = parse_qs(payload).get("name", [""])[0]
        self.send_response(200)
        self.send_header("content-type", "text/plain; charset=utf-8")
        self.send_header("set-cookie", "session=ok; HttpOnly")
        self.end_headers()
        self.wfile.write(f"name={name}".encode("utf-8"))

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return

    def _send(self, status: int, body: str) -> None:
        self.send_response(status)
        self.send_header("content-type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode("utf-8"))


if __name__ == "__main__":
    unittest.main()
