"""Lazy dependency detection for doctor / capabilities."""

from __future__ import annotations

import importlib.util
import shutil
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class DependencyItem:
    name: str
    kind: str  # python | binary
    available: bool
    optional: bool
    used_by: list[str] = field(default_factory=list)
    install_hint: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class DependencyReport:
    items: list[DependencyItem]
    ok: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "items": [i.to_dict() for i in self.items],
            "missing_required": [
                i.name for i in self.items if not i.available and not i.optional
            ],
            "missing_optional": [
                i.name for i in self.items if not i.available and i.optional
            ],
        }


def _has_module(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def _has_bin(name: str) -> bool:
    return shutil.which(name) is not None


def check_dependencies() -> DependencyReport:
    catalog: list[tuple[str, str, bool, list[str], str]] = [
        # name, kind, optional, used_by, hint
        # display_name, import_or_bin, kind, optional, used_by, hint
        ("Pillow", "PIL", "python", True, ["image"], "pip install 'paramedit[image]'"),
        ("OpenCV", "cv2", "python", True, ["image"], "pip install 'paramedit[image-cv]'"),
        ("rembg", "rembg", "python", True, ["image"], "pip install 'paramedit[image-ai]'"),
        ("numpy", "numpy", "python", True, ["image", "audio"], "pip install numpy"),
        ("ffmpeg", "ffmpeg", "binary", True, ["video", "audio"], "brew install ffmpeg / apt install ffmpeg"),
        ("ffprobe", "ffprobe", "binary", True, ["video", "audio"], "Installed with ffmpeg"),
        ("pydub", "pydub", "python", True, ["audio"], "pip install 'paramedit[audio]'"),
        ("whisper", "whisper", "python", True, ["audio"], "pip install 'paramedit[audio-ai]'"),
        ("python-docx", "docx", "python", True, ["document"], "pip install 'paramedit[document]'"),
        ("pandoc", "pandoc", "binary", True, ["document"], "brew install pandoc / apt install pandoc"),
        ("PyMuPDF", "fitz", "python", True, ["pdf"], "pip install 'paramedit[pdf]'"),
        ("pypdf", "pypdf", "python", True, ["pdf"], "pip install 'paramedit[pdf]'"),
        ("openpyxl", "openpyxl", "python", True, ["spreadsheet"], "pip install 'paramedit[spreadsheet]'"),
        ("pandas", "pandas", "python", True, ["spreadsheet"], "pip install 'paramedit[spreadsheet]'"),
        ("python-pptx", "pptx", "python", True, ["presentation"], "pip install 'paramedit[presentation]'"),
        ("mcp", "mcp", "python", True, ["mcp"], "pip install 'paramedit[mcp]'"),
        ("click", "click", "python", False, ["cli"], "pip install paramedit"),
    ]

    items: list[DependencyItem] = []
    for display, target, kind, optional, used_by, hint in catalog:
        if kind == "python":
            available = _has_module(target)
        else:
            available = _has_bin(target)
        items.append(
            DependencyItem(
                name=display,
                kind=kind,
                available=available,
                optional=optional,
                used_by=used_by,
                install_hint=hint,
            )
        )

    ok = all(i.available for i in items if not i.optional)
    return DependencyReport(items=items, ok=ok)


def require_module(import_name: str, *, extra: str, feature: str) -> Any:
    """Import a module or raise a clear InstallError."""
    try:
        return importlib.import_module(import_name)
    except ImportError as exc:
        raise ImportError(
            f"{feature} requires '{import_name}'. Install with: pip install 'paramedit[{extra}]'"
        ) from exc
