"""Code editing — patches, search/replace, format, syntax checks, diffs."""

from __future__ import annotations

import ast
import difflib
import re
import shutil
from pathlib import Path
from typing import Any

from paramedit.modules.base import EditModule
from paramedit.types import Capability, EditOptions, EditResult, FileInfo
from paramedit.utils.subprocess_safe import run_command, which_allowed


class CodeModule(EditModule):
    name = "code"

    def capabilities(self) -> list[Capability]:
        return [
            Capability("read", self.name, "Read a source file with metadata"),
            Capability("write", self.name, "Write/replace file contents with backup"),
            Capability("patch", self.name, "Apply a precise search/replace patch"),
            Capability("search_replace", self.name, "Project-wide search and replace"),
            Capability("refactor_rename", self.name, "Rename a symbol in a file (text-based)"),
            Capability("syntax_check", self.name, "Detect syntax errors (Python AST; others best-effort)"),
            Capability("diff", self.name, "Generate unified Git-style diffs"),
            Capability("format", self.name, "Format with allowlisted formatters when available"),
            Capability("backup", self.name, "Create an explicit backup of a file"),
        ]

    def inspect(self, path: Path) -> FileInfo:
        text = path.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        return FileInfo(
            path=str(path),
            exists=True,
            size_bytes=path.stat().st_size,
            mime_hint="text/plain",
            module=self.name,
            details={
                "lines": len(lines),
                "encoding": "utf-8",
                "extension": path.suffix.lower(),
                "preview": "\n".join(lines[:20]),
            },
        )

    def edit(self, operation: str, paths: list[Path], options: EditOptions, **kwargs: Any) -> EditResult:
        op = operation.lower().replace("-", "_")
        handlers = {
            "read": self._read,
            "write": self._write,
            "patch": self._patch,
            "search_replace": self._search_replace,
            "refactor_rename": self._refactor_rename,
            "syntax_check": self._syntax_check,
            "diff": self._diff,
            "format": self._format,
            "backup": self._backup,
        }
        if op not in handlers:
            return EditResult(
                success=False,
                operation=operation,
                module=self.name,
                input_paths=[str(p) for p in paths],
                output_path=None,
                error=f"Unknown code operation: {operation}",
            )
        return handlers[op](paths, options, **kwargs)

    def _read(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        info = self.inspect(src)
        return self.finish(
            operation="read",
            paths=paths,
            output=src,
            backup=None,
            options=options,
            message="File read",
            details=info.details,
        )

    def _write(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        content = kw.get("content")
        if content is None:
            return self.finish(
                operation="write",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error="Provide content",
            )
        out, backup = self.prepare_output(src, options, operation="write")
        # Writing code usually targets the same file with overwrite permission.
        if options.overwrite:
            out = src
            if options.backup and src.exists() and not options.dry_run:
                from paramedit.utils.backups import BackupManager

                backup = BackupManager(options.workspace or src.parent).create(src, operation="write")
        if options.dry_run:
            return self.finish(
                operation="write",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("write", out),
            )
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(str(content), encoding="utf-8")
        return self.finish(
            operation="write",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Wrote {out.name}",
            details={"bytes": len(str(content).encode("utf-8"))},
        )

    def _patch(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        old = kw.get("old")
        new = kw.get("new")
        if old is None or new is None:
            return self.finish(
                operation="patch",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error="Provide old and new text for patch",
            )
        text = src.read_text(encoding="utf-8")
        count = text.count(str(old))
        if count == 0:
            return self.finish(
                operation="patch",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error="old text not found",
            )
        replace_all = bool(kw.get("replace_all", False))
        if count > 1 and not replace_all:
            return self.finish(
                operation="patch",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error=f"old text matched {count} times; pass replace_all=true or refine the patch",
            )
        out, backup = self.prepare_output(src, options, operation="patch")
        if options.overwrite:
            out = src
            if options.backup and not options.dry_run:
                from paramedit.utils.backups import BackupManager

                backup = BackupManager(options.workspace or src.parent).create(src, operation="patch")
        if options.dry_run:
            return self.finish(
                operation="patch",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("patch", out),
                details={"matches": count},
            )
        updated = text.replace(str(old), str(new)) if replace_all else text.replace(str(old), str(new), 1)
        out.write_text(updated, encoding="utf-8")
        return self.finish(
            operation="patch",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Patched {count if replace_all else 1} occurrence(s)",
            details={"matches": count},
        )

    def _search_replace(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        root = paths[0] if paths else Path.cwd()
        find = str(kw.get("find", ""))
        replace = str(kw.get("replace", ""))
        glob = str(kw.get("glob", "*.*"))
        if not find:
            return self.finish(
                operation="search_replace",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error="Provide --find",
            )
        if root.is_file():
            files = [root]
        else:
            files = [p for p in root.rglob(glob) if p.is_file() and ".paramedit" not in p.parts]
        changed: list[str] = []
        if options.dry_run:
            for f in files:
                try:
                    if find in f.read_text(encoding="utf-8", errors="ignore"):
                        changed.append(str(f))
                except OSError:
                    continue
            return self.finish(
                operation="search_replace",
                paths=paths,
                output=root,
                backup=None,
                options=options,
                message=f"[dry-run] Would modify {len(changed)} file(s)",
                details={"files": changed},
            )
        from paramedit.utils.backups import BackupManager

        backup_mgr = BackupManager(options.workspace or (root if root.is_dir() else root.parent))
        for f in files:
            try:
                text = f.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            if find not in text:
                continue
            if options.backup:
                backup_mgr.create(f, operation="search_replace")
            f.write_text(text.replace(find, replace), encoding="utf-8")
            changed.append(str(f))
        return self.finish(
            operation="search_replace",
            paths=paths,
            output=root,
            backup=None,
            options=options,
            message=f"Modified {len(changed)} file(s)",
            details={"files": changed},
        )

    def _refactor_rename(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        old = str(kw.get("old", ""))
        new = str(kw.get("new", ""))
        if not old or not new:
            return self.finish(
                operation="refactor_rename",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error="Provide old and new symbol names",
            )
        pattern = re.compile(rf"\b{re.escape(old)}\b")
        text = src.read_text(encoding="utf-8")
        updated, n = pattern.subn(new, text)
        out, backup = self.prepare_output(src, options, operation="refactor_rename")
        if options.overwrite:
            out = src
            if options.backup and not options.dry_run:
                from paramedit.utils.backups import BackupManager

                backup = BackupManager(options.workspace or src.parent).create(
                    src, operation="refactor_rename"
                )
        if options.dry_run:
            return self.finish(
                operation="refactor_rename",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("refactor_rename", out),
                details={"replacements": n},
            )
        out.write_text(updated, encoding="utf-8")
        return self.finish(
            operation="refactor_rename",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Renamed '{old}' → '{new}' ({n} hits)",
            details={"replacements": n},
        )

    def _syntax_check(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        errors: list[dict[str, Any]] = []
        if src.suffix.lower() == ".py":
            try:
                ast.parse(src.read_text(encoding="utf-8"), filename=str(src))
            except SyntaxError as exc:
                errors.append(
                    {
                        "line": exc.lineno,
                        "offset": exc.offset,
                        "message": exc.msg,
                        "text": exc.text,
                    }
                )
        else:
            # Best-effort: ensure UTF-8 readable; optional ruff for many languages' lint.
            try:
                src.read_text(encoding="utf-8")
            except UnicodeDecodeError as exc:
                errors.append({"message": str(exc)})
            if which_allowed("ruff") and src.suffix.lower() in {".py"}:
                result = run_command(["ruff", "check", str(src)], timeout=60)
                if not result.ok:
                    errors.append({"message": result.stdout or result.stderr})
        ok = not errors
        return self.finish(
            operation="syntax_check",
            paths=paths,
            output=src,
            backup=None,
            options=options,
            success=ok,
            message="Syntax OK" if ok else "Syntax errors found",
            error=None if ok else "syntax errors",
            details={"errors": errors},
        )

    def _diff(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        if len(paths) < 2:
            # Diff against backup if available.
            from paramedit.utils.backups import BackupManager

            src = paths[0]
            backup = BackupManager(options.workspace or src.parent).latest_for(src)
            if not backup:
                return self.finish(
                    operation="diff",
                    paths=paths,
                    output=None,
                    backup=None,
                    options=options,
                    success=False,
                    error="Provide two files, or ensure a backup exists",
                )
            a, b = backup, src
        else:
            a, b = paths[0], paths[1]
        left = a.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
        right = b.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
        diff = "".join(
            difflib.unified_diff(left, right, fromfile=str(a), tofile=str(b))
        )
        out = options.output
        if out and not options.dry_run:
            out.write_text(diff, encoding="utf-8")
        return self.finish(
            operation="diff",
            paths=[a, b],
            output=out,
            backup=None,
            options=options,
            message="Diff generated",
            details={"diff": diff},
        )

    def _format(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        ext = src.suffix.lower()
        formatter: list[str] | None = None
        if ext == ".py" and which_allowed("ruff"):
            formatter = ["ruff", "format", str(src)]
        elif ext == ".py" and which_allowed("black"):
            formatter = ["black", str(src)]
        elif ext in {".js", ".ts", ".tsx", ".jsx", ".json", ".css", ".html"} and which_allowed(
            "prettier"
        ):
            formatter = ["prettier", "--write", str(src)]
        elif ext == ".go" and which_allowed("gofmt"):
            formatter = ["gofmt", "-w", str(src)]
        elif ext == ".rs" and which_allowed("rustfmt"):
            formatter = ["rustfmt", str(src)]
        elif ext in {".c", ".cpp", ".h", ".hpp"} and which_allowed("clang-format"):
            formatter = ["clang-format", "-i", str(src)]

        if not formatter:
            # Built-in Python cleanup: normalize newlines / trailing spaces.
            if options.dry_run:
                return self.finish(
                    operation="format",
                    paths=paths,
                    output=src,
                    backup=None,
                    options=options,
                    message=self.dry_message("format", src),
                )
            from paramedit.utils.backups import BackupManager

            backup = None
            if options.backup and options.overwrite:
                backup = BackupManager(options.workspace or src.parent).create(src, operation="format")
            text = src.read_text(encoding="utf-8")
            cleaned = "\n".join(line.rstrip() for line in text.splitlines()) + "\n"
            out = src if options.overwrite else src.with_name(f"{src.stem}_formatted{src.suffix}")
            out.write_text(cleaned, encoding="utf-8")
            return self.finish(
                operation="format",
                paths=paths,
                output=out,
                backup=backup,
                options=options,
                message="Applied built-in whitespace format",
            )

        if options.dry_run:
            return self.finish(
                operation="format",
                paths=paths,
                output=src,
                backup=None,
                options=options,
                message=self.dry_message("format", src),
                details={"formatter": formatter},
            )
        from paramedit.utils.backups import BackupManager

        backup = None
        if options.backup:
            backup = BackupManager(options.workspace or src.parent).create(src, operation="format")
        # Formatters typically edit in place — copy to side file first if not overwriting.
        target = src
        if not options.overwrite:
            target = src.with_name(f"{src.stem}_formatted{src.suffix}")
            shutil.copy2(src, target)
            formatter = [formatter[0], *[a if a != str(src) else str(target) for a in formatter[1:]]]
        result = run_command(formatter, timeout=120)
        ok = result.ok
        return self.finish(
            operation="format",
            paths=paths,
            output=target if ok else None,
            backup=backup if ok else None,
            options=options,
            success=ok,
            message="Formatted" if ok else (result.stderr or result.stdout or "format failed"),
            error=None if ok else (result.stderr or result.stdout),
            details={"formatter": formatter},
        )

    def _backup(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        from paramedit.utils.backups import BackupManager

        if options.dry_run:
            return self.finish(
                operation="backup",
                paths=paths,
                output=src,
                backup=None,
                options=options,
                message=f"[dry-run] Would backup {src}",
            )
        backup = BackupManager(options.workspace or src.parent).create(src, operation="backup")
        return self.finish(
            operation="backup",
            paths=paths,
            output=src,
            backup=backup,
            options=options,
            message="Backup created",
        )
