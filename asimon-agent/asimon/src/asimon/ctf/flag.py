from __future__ import annotations

import re

from asimon.ctf.models import Evidence, FlagValidationResult

DEFAULT_FLAG_PATTERN = r"FLAG\{[^}\s]{1,256}\}|flag\{[^}\s]{1,256}\}"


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
