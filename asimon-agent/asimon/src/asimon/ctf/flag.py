from __future__ import annotations

import re

from asimon.ctf.models import Evidence, FlagValidationResult

# Require at least one alphanumeric character inside the braces to avoid
# matching placeholder strings like "flag{...}" or "FLAG{???}" that may
# appear in writeups or prompt descriptions.
DEFAULT_FLAG_PATTERN = (
    r"FLAG\{[^}\s]*[a-zA-Z0-9][^}\s]*\}"
    r"|"
    r"flag\{[^}\s]*[a-zA-Z0-9][^}\s]*\}"
)

# ---- ReDoS guard rails ----
# Patterns that contain nested quantifiers (e.g. (a+)+, (a*)*) are a
# well-known source of catastrophic backtracking.  We reject them at
# compile time so that an attacker (or misconfigured challenge) cannot
# cause the server to stall on a malicious pattern.
#
# The check looks for a quantifier immediately followed by another
# quantifier or a group that itself contains quantifiers.  It is not
# exhaustive, but it blocks the most common ReDoS vectors.
_MAX_PATTERN_LENGTH = 500
_NESTED_QUANTIFIER_RE = re.compile(
    r"[\*\+\?]\s*[\*\+\?\{]"
    r"|"
    r"\}\s*[\*\+\?]"
)


def _validate_pattern_safety(pattern: str) -> None:
    """Raise ValueError when *pattern* is likely to trigger ReDoS."""
    if len(pattern) > _MAX_PATTERN_LENGTH:
        raise ValueError(
            f"flag pattern too long ({len(pattern)} > {_MAX_PATTERN_LENGTH})"
        )
    if _NESTED_QUANTIFIER_RE.search(pattern):
        raise ValueError(
            "flag pattern contains nested quantifiers that may cause "
            "catastrophic backtracking"
        )


def validate_flag(
    content: str,
    *,
    pattern: str = DEFAULT_FLAG_PATTERN,
    source: str | None = None,
    evidence_window: int = 80,
) -> FlagValidationResult:
    """Find the first valid flag-like token and keep a bounded evidence excerpt."""

    if evidence_window < 0:
        raise ValueError("evidence_window must be non-negative")
    _validate_pattern_safety(pattern)
    compiled = re.compile(pattern)
    match = compiled.search(content)
    if match is None:
        return FlagValidationResult(accepted=False, pattern=pattern, source=source)

    start, end = match.span()
    excerpt_start = max(0, start - evidence_window)
    excerpt_end = min(len(content), end + evidence_window)
    excerpt = content[excerpt_start:excerpt_end].replace("\r", "\\r").replace("\n", "\\n")

    return FlagValidationResult(
        accepted=True,
        flag=match.group(0),
        pattern=pattern,
        source=source,
        evidence=Evidence(
            source=source or "inline-content",
            excerpt=excerpt,
            start_offset=start,
            end_offset=end,
        ),
    )
