from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from urllib.parse import urljoin, urlparse


class OodaPhase(StrEnum):
    OBSERVE = "observe"
    ORIENT = "orient"
    DECIDE = "decide"
    ACT = "act"
    REFLECT = "reflect"


@dataclass(frozen=True)
class ChallengeBudget:
    max_rounds: int = 8
    max_tool_calls: int = 40
    max_seconds: int = 120

    def __post_init__(self) -> None:
        for name, value in (
            ("max_rounds", self.max_rounds),
            ("max_tool_calls", self.max_tool_calls),
            ("max_seconds", self.max_seconds),
        ):
            if value <= 0:
                raise ValueError(f"{name} must be positive")


@dataclass(frozen=True)
class ChallengeSpec:
    title: str
    target_url: str
    goal: str
    challenge_type: str = "Web CTF"
    flag_pattern: str = r"FLAG\{[^}\s]{1,256}\}|flag\{[^}\s]{1,256}\}"
    allowed_hosts: tuple[str, ...] = field(default_factory=tuple)
    budget: ChallengeBudget = field(default_factory=ChallengeBudget)

    def __post_init__(self) -> None:
        title = self.title.strip()
        goal = self.goal.strip()
        challenge_type = self.challenge_type.strip()
        target = self.target_url.strip()
        if not title:
            raise ValueError("title must not be empty")
        if not goal:
            raise ValueError("goal must not be empty")
        if not challenge_type:
            raise ValueError("challenge_type must not be empty")

        parsed = urlparse(target)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("target_url must be an absolute http(s) URL")

        normalized_hosts = tuple(dict.fromkeys(_normalize_host(host) for host in self.allowed_hosts))
        if not normalized_hosts:
            normalized_hosts = (_normalize_host(parsed.netloc),)

        object.__setattr__(self, "title", title)
        object.__setattr__(self, "goal", goal)
        object.__setattr__(self, "challenge_type", challenge_type)
        object.__setattr__(self, "target_url", target)
        object.__setattr__(self, "allowed_hosts", normalized_hosts)

    def resolve_url(self, candidate: str) -> str:
        return urljoin(self.target_url, candidate)

    def is_url_allowed(self, candidate: str) -> bool:
        parsed = urlparse(self.resolve_url(candidate))
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            return False
        return _normalize_host(parsed.netloc) in self.allowed_hosts


@dataclass(frozen=True)
class Evidence:
    source: str
    excerpt: str
    start_offset: int
    end_offset: int


@dataclass(frozen=True)
class FlagValidationResult:
    accepted: bool
    pattern: str
    source: str | None = None
    flag: str | None = None
    evidence: Evidence | None = None


@dataclass(frozen=True)
class SolvePathScoreInput:
    clue_support: float
    flag_proximity: float
    history_success: float
    estimated_cost: float
    risk_level: float


def _normalize_host(host: str) -> str:
    normalized = host.strip().lower()
    if not normalized:
        raise ValueError("allowed host must not be empty")
    return normalized


# Hostnames that refer to loopback / unspecified addresses inside a Docker
# container.  Workers run in isolated containers where 127.0.0.1 points to
# the container itself, not the Docker host.  We auto-translate these to
# host.docker.internal so the agent can reach the actual CTF targets.
_DOCKER_HOST_TRANSLATION: dict[str, str] = {
    "127.0.0.1": "host.docker.internal",
    "localhost": "host.docker.internal",
    "0.0.0.0": "host.docker.internal",
}


def _translate_loopback_to_docker_host(raw_url: str) -> str:
    """Replace loopback / unspecified hostnames with host.docker.internal."""
    parsed = urlparse(raw_url)
    hostname = (parsed.hostname or "").lower()
    if hostname not in _DOCKER_HOST_TRANSLATION:
        return raw_url
    new_host = _DOCKER_HOST_TRANSLATION[hostname]
    new_netloc = new_host
    if parsed.port:
        new_netloc = f"{new_host}:{parsed.port}"
    return parsed._replace(netloc=new_netloc).geturl()
