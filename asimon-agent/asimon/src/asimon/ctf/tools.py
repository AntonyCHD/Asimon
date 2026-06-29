from __future__ import annotations

from http.cookiejar import CookieJar
from dataclasses import dataclass
from urllib.parse import urlencode
from urllib.error import HTTPError, URLError
from urllib.request import HTTPCookieProcessor, Request, build_opener

from asimon.ctf.models import ChallengeSpec


@dataclass(frozen=True)
class FetchResult:
    target: str
    allowed: bool
    status: str
    status_code: int | None
    body: str
    summary: str


class HttpSession:
    """Authorized same-target HTTP session with cookie persistence."""

    def __init__(self, spec: ChallengeSpec, *, timeout: float = 5.0) -> None:
        self.spec = spec
        self.timeout = timeout
        self.cookies = CookieJar()
        self.opener = build_opener(HTTPCookieProcessor(self.cookies))

    def get(self, target: str) -> FetchResult:
        return self.request("GET", target)

    def post_form(self, target: str, data: dict[str, str | int | bool]) -> FetchResult:
        payload = urlencode({key: str(value) for key, value in data.items()}).encode("utf-8")
        return self.request(
            "POST",
            target,
            body=payload,
            headers={"content-type": "application/x-www-form-urlencoded"},
        )

    def request(
        self,
        method: str,
        target: str,
        *,
        body: bytes | None = None,
        headers: dict[str, str] | None = None,
    ) -> FetchResult:
        if not self.spec.is_url_allowed(target):
            return FetchResult(
                target=target,
                allowed=False,
                status="blocked",
                status_code=None,
                body="",
                summary=f"Blocked out-of-scope target: {target}",
            )

        url = self.spec.resolve_url(target)
        request_headers = {"user-agent": "asimon-ctf-agent/0.1", **(headers or {})}
        request = Request(url, data=body, headers=request_headers, method=method)
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                # ---- validate final URL after redirects ----
                final_url = response.geturl()
                if not self.spec.is_url_allowed(final_url):
                    return FetchResult(
                        target=target,
                        allowed=False,
                        status="blocked",
                        status_code=None,
                        body="",
                        summary=f"Blocked redirect to out-of-scope target: {final_url}",
                    )
                raw = response.read()
                response_body = raw.decode("utf-8", errors="replace")
                status_code = response.status
        except HTTPError as exc:
            # ---- validate final URL after redirect chain (even for errors) ----
            final_url = getattr(exc, "url", None) or exc.geturl()
            if not self.spec.is_url_allowed(final_url):
                return FetchResult(
                    target=target,
                    allowed=False,
                    status="blocked",
                    status_code=None,
                    body="",
                    summary=f"Blocked redirect to out-of-scope target: {final_url}",
                )
            response_body = exc.read().decode("utf-8", errors="replace")
            return FetchResult(
                target=target,
                allowed=True,
                status="failed",
                status_code=exc.code,
                body=response_body,
                summary=f"{method} {url} returned HTTP {exc.code}",
            )
        except URLError as exc:
            return FetchResult(
                target=target,
                allowed=True,
                status="failed",
                status_code=None,
                body="",
                summary=f"{method} request failed for {url}: {exc.reason}",
            )

        return FetchResult(
            target=target,
            allowed=True,
            status="success",
            status_code=status_code,
            body=response_body,
            summary=f"{method} {url} with HTTP {status_code}",
        )


def fetch_page(spec: ChallengeSpec, target: str, *, timeout: float = 5.0) -> FetchResult:
    return HttpSession(spec, timeout=timeout).get(target)
