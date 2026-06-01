from __future__ import annotations

from contextlib import AbstractContextManager
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread


@dataclass(frozen=True)
class DemoScenario:
    id: str
    title: str
    goal: str
    flag_path: str
    pages: dict[str, tuple[str, str]]


def demo_scenarios(flag_prefix: str = "flag") -> dict[str, DemoScenario]:
    return {
        "direct": DemoScenario(
            id="direct",
            title="Direct flag link",
            goal="Follow the visible link and recover the flag",
            flag_path="/flag",
            pages={
                "/": ("text/html", '<h1>Warmup</h1><a href="/flag">flag</a>'),
                "/flag": ("text/plain", f"local smoke response: {flag_prefix}{{direct_flag_ok}}"),
            },
        ),
        "robots": DemoScenario(
            id="robots",
            title="Robots disclosure",
            goal="Inspect robots.txt and follow the disclosed admin path",
            flag_path="/admin/flag",
            pages={
                "/": ("text/html", "<h1>Portal</h1><p>Indexing policy: /robots.txt</p>"),
                "/robots.txt": ("text/plain", "User-agent: *\nDisallow: /admin/flag\n"),
                "/admin/flag": ("text/plain", f"restricted panel: {flag_prefix}{{robots_disclosure_ok}}"),
            },
        ),
        "source_hint": DemoScenario(
            id="source_hint",
            title="Source hint",
            goal="Read the exposed source hint and request the configured flag path",
            flag_path="/debug/flag",
            pages={
                "/": ("text/html", '<h1>Debug build</h1><a href="/source.txt">source</a>'),
                "/source.txt": ("text/plain", "DEBUG=True\nFLAG_PATH=/debug/flag\n"),
                "/debug/flag": ("text/plain", f"debug output: {flag_prefix}{{source_hint_ok}}"),
            },
        ),
    }


class DemoTarget(AbstractContextManager["DemoTarget"]):
    def __init__(
        self,
        *,
        host: str = "127.0.0.1",
        port: int = 0,
        flag: str = "flag{local_smoke_ok}",
        scenario: DemoScenario | None = None,
    ) -> None:
        self.host = host
        self.port = port
        self.flag = flag
        self.scenario = scenario
        self._server: ThreadingHTTPServer | None = None
        self._thread: Thread | None = None

    @property
    def base_url(self) -> str:
        if self._server is None:
            raise RuntimeError("demo target is not running")
        host, port = self._server.server_address
        return f"http://{host}:{port}/"

    def __enter__(self) -> "DemoTarget":
        flag = self.flag
        pages = self.scenario.pages if self.scenario else {
            "/": ("text/html", '<a href="/flag">flag</a>'),
            "/flag": ("text/plain", f"local smoke response: {flag}"),
        }

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                path = self.path.split("?", 1)[0]
                if path == "/cookie-check":
                    cookie = self.headers.get("cookie", "")
                    if "asimon_session=ok" in cookie:
                        self._send(200, "text/plain", "session=ok")
                    else:
                        self._send(401, "text/plain", "missing session")
                    return
                if path in pages:
                    content_type, body = pages[path]
                    self._send(200, content_type, body)
                    return
                self._send(404, "text/plain", "not found")

            def do_POST(self) -> None:
                path = self.path.split("?", 1)[0]
                if path == "/echo":
                    length = int(self.headers.get("content-length", "0"))
                    body = self.rfile.read(length).decode("utf-8", errors="replace")
                    self._send(200, "text/plain", body, headers={"set-cookie": "asimon_session=ok"})
                    return
                self._send(404, "text/plain", "not found")

            def log_message(self, format: str, *args: object) -> None:
                return

            def _send(
                self,
                status: int,
                content_type: str,
                body: str,
                *,
                headers: dict[str, str] | None = None,
            ) -> None:
                payload = body.encode("utf-8")
                self.send_response(status)
                self.send_header("content-type", f"{content_type}; charset=utf-8")
                self.send_header("content-length", str(len(payload)))
                for key, value in (headers or {}).items():
                    self.send_header(key, value)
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
