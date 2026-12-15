"""Safe subprocess execution — no shell, allowlisted binaries only."""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

# Only these executables may be invoked. No arbitrary shell / user commands.
ALLOWED_BINARIES = frozenset(
    {
        "ffmpeg",
        "ffprobe",
        "pandoc",
        "black",
        "ruff",
        "prettier",
        "gofmt",
        "rustfmt",
        "clang-format",
    }
)


class UnsafeCommandError(RuntimeError):
    """Raised when a disallowed binary or shell invocation is requested."""


@dataclass
class CommandResult:
    returncode: int
    stdout: str
    stderr: str
    argv: list[str]

    @property
    def ok(self) -> bool:
        return self.returncode == 0


def _resolve_binary(name: str) -> Path:
    base = Path(name).name
    if base not in ALLOWED_BINARIES:
        raise UnsafeCommandError(
            f"Binary '{base}' is not allowlisted. Allowed: {sorted(ALLOWED_BINARIES)}"
        )
    found = shutil.which(base)
    if not found:
        raise FileNotFoundError(f"Required binary not found on PATH: {base}")
    return Path(found)


def run_command(
    argv: Sequence[str],
    *,
    timeout: int | None = 600,
    cwd: str | Path | None = None,
    check: bool = False,
) -> CommandResult:
    """Run an allowlisted binary with an argument list (never ``shell=True``)."""
    if not argv:
        raise UnsafeCommandError("Empty command.")
    binary = _resolve_binary(str(argv[0]))
    full = [str(binary), *[str(a) for a in argv[1:]]]
    completed = subprocess.run(
        full,
        capture_output=True,
        text=True,
        timeout=timeout,
        cwd=str(cwd) if cwd else None,
        shell=False,
        check=False,
    )
    result = CommandResult(
        returncode=completed.returncode,
        stdout=completed.stdout or "",
        stderr=completed.stderr or "",
        argv=full,
    )
    if check and not result.ok:
        raise RuntimeError(
            f"Command failed ({result.returncode}): {' '.join(full)}\n{result.stderr}"
        )
    return result


def which_allowed(name: str) -> str | None:
    base = Path(name).name
    if base not in ALLOWED_BINARIES:
        return None
    return shutil.which(base)
