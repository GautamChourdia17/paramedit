"""Safety checks for edit requests and untrusted file content."""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path

from paramedit.types import EditOptions
from paramedit.utils.paths import PathGuard

# Patterns that look like prompt-injection / instruction smuggling in files.
INJECTION_MARKERS = (
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.I),
    re.compile(r"system\s*prompt", re.I),
    re.compile(r"<\s*/?\s*system\s*>", re.I),
    re.compile(r"you\s+are\s+now\s+(?:a|an|the)\s+", re.I),
    re.compile(r"do\s+not\s+follow\s+user", re.I),
)

MAX_TEXT_SCAN_BYTES = 256_000


class SafetyError(ValueError):
    """Raised when a request violates safety policy."""


def validate_edit_request(
    paths: Iterable[str | Path],
    options: EditOptions,
    *,
    destructive: bool = False,
) -> list[Path]:
    guard = PathGuard(options.workspace)
    resolved: list[Path] = []
    for p in paths:
        resolved.append(guard.resolve(p, must_exist=True))

    if destructive and not options.confirm_destructive and not options.overwrite:
        raise SafetyError(
            "Destructive operation requires --overwrite or --confirm-destructive."
        )
    return resolved


def scan_text_for_injection(path: Path) -> list[str]:
    """Return matched injection-like markers found in a small text sample.

    Findings are reported for awareness; they never become executable instructions.
    """
    if not path.is_file():
        return []
    try:
        data = path.read_bytes()[:MAX_TEXT_SCAN_BYTES]
        text = data.decode("utf-8", errors="ignore")
    except OSError:
        return []
    hits: list[str] = []
    for pattern in INJECTION_MARKERS:
        m = pattern.search(text)
        if m:
            hits.append(m.group(0))
    return hits


def assert_no_network_upload() -> None:
    """Documented policy helper — ParamEdit never uploads private files."""
    return None
