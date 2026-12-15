"""Undo history for ParamEdit operations."""

from __future__ import annotations

import json
import shutil
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


@dataclass
class HistoryEntry:
    id: str
    timestamp: float
    operation: str
    module: str
    input_paths: list[str]
    output_path: str | None
    backup_path: str | None
    details: dict[str, Any]


class HistoryStore:
    """Persistent undo stack stored under ``.paramedit/history.json``."""

    def __init__(self, root: Path | None = None) -> None:
        self.root = (root or Path.cwd()).resolve()
        self.path = self.root / ".paramedit" / "history.json"

    def _load(self) -> list[dict]:
        if not self.path.exists():
            return []
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return []

    def _save(self, entries: list[dict]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(entries, indent=2), encoding="utf-8")

    def record(
        self,
        *,
        operation: str,
        module: str,
        input_paths: list[str],
        output_path: str | None,
        backup_path: str | None,
        details: dict[str, Any] | None = None,
    ) -> HistoryEntry:
        entries = self._load()
        entry = HistoryEntry(
            id=f"{int(time.time() * 1000)}-{len(entries)}",
            timestamp=time.time(),
            operation=operation,
            module=module,
            input_paths=input_paths,
            output_path=output_path,
            backup_path=backup_path,
            details=details or {},
        )
        entries.append(asdict(entry))
        # Keep last 200 entries to stay light on disk/RAM.
        self._save(entries[-200:])
        return entry

    def undo_last(self) -> dict[str, Any]:
        entries = self._load()
        if not entries:
            return {"success": False, "error": "Nothing to undo."}

        entry = entries.pop()
        backup = entry.get("backup_path")
        output = entry.get("output_path")
        restored: list[str] = []
        removed: list[str] = []

        if backup and Path(backup).exists():
            originals = entry.get("input_paths") or []
            if originals:
                target = Path(originals[0])
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(backup, target)
                restored.append(str(target))

        # If a side-car edited file was created (non-overwrite), remove it.
        if output and Path(output).exists():
            out = Path(output)
            originals = {str(Path(p).resolve()) for p in (entry.get("input_paths") or [])}
            if str(out.resolve()) not in originals:
                out.unlink()
                removed.append(str(out))

        self._save(entries)
        return {
            "success": True,
            "undone": entry,
            "restored": restored,
            "removed": removed,
            "message": "Last edit undone.",
        }

    def list_entries(self, limit: int = 20) -> list[dict]:
        return self._load()[-limit:]
