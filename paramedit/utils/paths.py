"""Path resolution and workspace boundary enforcement."""

from __future__ import annotations

import os
from pathlib import Path


class PathTraversalError(ValueError):
    """Raised when a path escapes the allowed workspace."""


class PathGuard:
    """Restrict file access to an optional workspace root."""

    def __init__(self, workspace: Path | None = None) -> None:
        self.workspace = workspace.resolve() if workspace else None

    def resolve(self, path: str | Path, *, must_exist: bool = False) -> Path:
        return resolve_safe_path(path, workspace=self.workspace, must_exist=must_exist)

    def ensure_parent(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)


def resolve_safe_path(
    path: str | Path,
    *,
    workspace: Path | None = None,
    must_exist: bool = False,
) -> Path:
    """Resolve a path, blocking traversal outside the workspace when set."""
    raw = Path(os.path.expanduser(str(path)))
    if not raw.is_absolute() and workspace is not None:
        candidate = (workspace / raw).resolve()
    else:
        candidate = raw.resolve()

    if workspace is not None:
        root = workspace.resolve()
        try:
            candidate.relative_to(root)
        except ValueError as exc:
            raise PathTraversalError(
                f"Path '{path}' is outside workspace '{root}'."
            ) from exc

    if must_exist and not candidate.exists():
        raise FileNotFoundError(f"File not found: {candidate}")

    return candidate


def default_output_path(
    source: Path,
    *,
    suffix: str | None = None,
    tag: str = "edited",
    output: Path | None = None,
    overwrite: bool = False,
) -> Path:
    """Choose a non-destructive output path unless overwrite is allowed."""
    if output is not None:
        return output
    if overwrite:
        return source

    stem = source.stem
    ext = suffix if suffix is not None else source.suffix
    candidate = source.with_name(f"{stem}_{tag}{ext}")
    counter = 1
    while candidate.exists():
        candidate = source.with_name(f"{stem}_{tag}_{counter}{ext}")
        counter += 1
    return candidate


EXTENSION_MODULE_MAP: dict[str, str] = {
    ".png": "image",
    ".jpg": "image",
    ".jpeg": "image",
    ".gif": "image",
    ".webp": "image",
    ".bmp": "image",
    ".tiff": "image",
    ".tif": "image",
    ".mp4": "video",
    ".mov": "video",
    ".avi": "video",
    ".mkv": "video",
    ".webm": "video",
    ".m4v": "video",
    ".mp3": "audio",
    ".wav": "audio",
    ".flac": "audio",
    ".ogg": "audio",
    ".m4a": "audio",
    ".aac": "audio",
    ".docx": "document",
    ".doc": "document",
    ".pdf": "pdf",
    ".xlsx": "spreadsheet",
    ".xls": "spreadsheet",
    ".csv": "spreadsheet",
    ".pptx": "presentation",
    ".ppt": "presentation",
    ".py": "code",
    ".js": "code",
    ".ts": "code",
    ".tsx": "code",
    ".jsx": "code",
    ".java": "code",
    ".go": "code",
    ".rs": "code",
    ".rb": "code",
    ".php": "code",
    ".c": "code",
    ".cpp": "code",
    ".h": "code",
    ".hpp": "code",
    ".cs": "code",
    ".swift": "code",
    ".kt": "code",
    ".md": "code",
    ".json": "code",
    ".yaml": "code",
    ".yml": "code",
    ".toml": "code",
    ".html": "code",
    ".css": "code",
    ".sql": "code",
    ".sh": "code",
    ".txt": "code",
}


def guess_module(path: Path) -> str | None:
    return EXTENSION_MODULE_MAP.get(path.suffix.lower())
