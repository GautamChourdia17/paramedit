"""Base class for editing modules."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from paramedit.types import Capability, EditOptions, EditResult, FileInfo
from paramedit.utils.backups import BackupManager
from paramedit.utils.history import HistoryStore
from paramedit.utils.paths import PathGuard, default_output_path


class EditModule(ABC):
    name: str = "base"

    @abstractmethod
    def capabilities(self) -> list[Capability]:
        raise NotImplementedError

    @abstractmethod
    def inspect(self, path: Path) -> FileInfo:
        raise NotImplementedError

    @abstractmethod
    def edit(self, operation: str, paths: list[Path], options: EditOptions, **kwargs: Any) -> EditResult:
        raise NotImplementedError

    def prepare_output(
        self,
        source: Path,
        options: EditOptions,
        *,
        suffix: str | None = None,
        tag: str = "edited",
        operation: str = "edit",
    ) -> tuple[Path, Path | None]:
        """Resolve output path and optionally create a backup of the source."""
        out = default_output_path(
            source,
            suffix=suffix,
            tag=tag,
            output=options.output,
            overwrite=options.overwrite,
        )
        if options.workspace:
            PathGuard(options.workspace).resolve(out)

        backup: Path | None = None
        if options.backup and options.overwrite and source.exists() and out.resolve() == source.resolve():
            if not options.dry_run:
                root = options.workspace or source.parent
                backup = BackupManager(root).create(source, operation=operation)
        return out, backup

    def finish(
        self,
        *,
        operation: str,
        paths: list[Path],
        output: Path | None,
        backup: Path | None,
        options: EditOptions,
        message: str = "",
        details: dict[str, Any] | None = None,
        success: bool = True,
        error: str | None = None,
    ) -> EditResult:
        result = EditResult(
            success=success,
            operation=operation,
            module=self.name,
            input_paths=[str(p) for p in paths],
            output_path=str(output) if output else None,
            backup_path=str(backup) if backup else None,
            dry_run=options.dry_run,
            message=message,
            details=details or {},
            error=error,
        )
        if success and not options.dry_run and output is not None:
            root = options.workspace or (paths[0].parent if paths else Path.cwd())
            HistoryStore(root).record(
                operation=operation,
                module=self.name,
                input_paths=[str(p) for p in paths],
                output_path=str(output),
                backup_path=str(backup) if backup else None,
                details=details or {},
            )
        return result

    def dry_message(self, operation: str, output: Path) -> str:
        return f"[dry-run] Would run '{operation}' → {output}"
