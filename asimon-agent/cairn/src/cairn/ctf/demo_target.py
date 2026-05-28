from __future__ import annotations

from contextlib import AbstractContextManager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread


class DemoTarget(AbstractContextManager["DemoTarget"]):
    def __init__(self, *, host: str = "127.0.0.1", port: int = 0, flag: str = "flag{local_smoke_ok}") -> None:
        self.host = host
        self.port = port
        self.flag = flag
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

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                if self.path == "/":
                    self._send(200, "text/html", '<a href="/flag">flag</a>')
                    return
                if self.path == "/flag":
                    self._send(200, "text/plain", f"local smoke response: {flag}")
                    return
                self._send(404, "text/plain", "not found")

            def log_message(self, format: str, *args: object) -> None:
                return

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
