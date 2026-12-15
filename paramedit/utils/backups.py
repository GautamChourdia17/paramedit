"""Automatic file backups before destructive edits."""

from __future__ import annotations

import json
import shutil
import time
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class BackupRecord:
    original: str
    backup: str
    created_at: float
    operation: str


class BackupManager:
    """Copy originals into ``.paramedit/backups`` before overwrite."""

    def __init__(self, root: Path | None = None) -> None:
        self.root = (root or Path.cwd()).resolve()
        self.backup_dir = self.root / ".paramedit" / "backups"
        self.index_path = self.root / ".paramedit" / "backups.json"

    def _load_index(self) -> list[dict]:
        if not self.index_path.exists():
            return []
        try:
            return json.loads(self.index_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return []

    def _save_index(self, records: list[dict]) -> None:
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        self.index_path.write_text(json.dumps(records, indent=2), encoding="utf-8")

    def create(self, source: Path, *, operation: str = "edit") -> Path | None:
        if not source.exists() or not source.is_file():
            return None
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        backup_name = f"{source.stem}_{stamp}{source.suffix}.bak"
        dest = self.backup_dir / backup_name
        # Avoid collisions within the same second.
        n = 1
        while dest.exists():
            dest = self.backup_dir / f"{source.stem}_{stamp}_{n}{source.suffix}.bak"
            n += 1
        shutil.copy2(source, dest)
        records = self._load_index()
        records.append(
            asdict(
                BackupRecord(
                    original=str(source.resolve()),
                    backup=str(dest.resolve()),
                    created_at=time.time(),
                    operation=operation,
                )
            )
        )
        self._save_index(records)
        return dest

    def latest_for(self, original: Path) -> Path | None:
        key = str(original.resolve())
        matches = [r for r in self._load_index() if r.get("original") == key]
        if not matches:
            return None
        matches.sort(key=lambda r: r.get("created_at", 0), reverse=True)
        path = Path(matches[0]["backup"])
        return path if path.exists() else None
