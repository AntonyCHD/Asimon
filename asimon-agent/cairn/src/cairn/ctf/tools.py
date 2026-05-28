from __future__ import annotations

from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from cairn.ctf.models import ChallengeSpec


@dataclass(frozen=True)
class FetchResult:
    target: str
    allowed: bool
    status: str
    status_code: int | None
    body: str
    summary: str


def fetch_page(spec: ChallengeSpec, target: str, *, timeout: float = 5.0) -> FetchResult:
    if not spec.is_url_allowed(target):
        return FetchResult(
            target=target,
            allowed=False,
            status="blocked",
            status_code=None,
            body="",
            summary=f"Blocked out-of-scope target: {target}",
        )

    url = spec.resolve_url(target)
    request = Request(url, headers={"user-agent": "asimon-ctf-agent/0.1"})
    try:
        with urlopen(request, timeout=timeout) as response:
            raw = response.read()
            body = raw.decode("utf-8", errors="replace")
            status_code = response.status
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        return FetchResult(
            target=target,
            allowed=True,
            status="failed",
            status_code=exc.code,
            body=body,
            summary=f"HTTP {exc.code} from {url}",
        )
    except URLError as exc:
        return FetchResult(
            target=target,
            allowed=True,
            status="failed",
            status_code=None,
            body="",
            summary=f"Request failed for {url}: {exc.reason}",
        )

    return FetchResult(
        target=target,
        allowed=True,
        status="success",
        status_code=status_code,
        body=body,
        summary=f"Fetched {url} with HTTP {status_code}",
    )
