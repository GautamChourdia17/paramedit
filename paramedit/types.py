"""Shared types for ParamEdit."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class ModuleName(str, Enum):
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"
    DOCUMENT = "document"
    PDF = "pdf"
    SPREADSHEET = "spreadsheet"
    PRESENTATION = "presentation"
    CODE = "code"


@dataclass
class Capability:
    name: str
    module: str
    description: str
    status: str = "supported"  # supported | experimental | unsupported
    requires: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class FileInfo:
    path: str
    exists: bool
    size_bytes: int
    mime_hint: str
    module: str | None
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class EditResult:
    success: bool
    operation: str
    module: str
    input_paths: list[str]
    output_path: str | None
    backup_path: str | None = None
    dry_run: bool = False
    message: str = ""
    details: dict[str, Any] = field(default_factory=dict)
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class EditOptions:
    """Common options applied to every edit."""

    dry_run: bool = False
    overwrite: bool = False
    output: Path | None = None
    backup: bool = True
    workspace: Path | None = None
    confirm_destructive: bool = False
    json_mode: bool = False
