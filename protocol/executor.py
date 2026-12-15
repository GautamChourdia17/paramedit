"""Execute validated ParamEdit Protocol documents via EditEngine."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from paramedit.engine import EditEngine
from paramedit.types import EditOptions
from protocol.validator import ValidationError, validate_protocol


def _resolve_inputs(
    raw: Any,
    *,
    selected_file: str | Path | None,
) -> list[str | Path]:
    if raw is None:
        if selected_file is None:
            return []
        return [selected_file]
    if isinstance(raw, str):
        if raw == "selected_file":
            if not selected_file:
                raise ValidationError("selected_file referenced but no file is selected")
            return [selected_file]
        return [raw]
    paths: list[str | Path] = []
    for item in raw:
        if item == "selected_file":
            if not selected_file:
                raise ValidationError("selected_file referenced but no file is selected")
            paths.append(selected_file)
        else:
            paths.append(item)
    return paths


def _options_from_doc(
    document: dict[str, Any],
    *,
    force_dry_run: bool = False,
    workspace: Path | None = None,
) -> EditOptions:
    opts = document.get("options") or {}
    ws = opts.get("workspace")
    resolved_ws = Path(ws).resolve() if ws else workspace
    return EditOptions(
        dry_run=True if force_dry_run else bool(opts.get("dry_run", False)),
        overwrite=bool(opts.get("overwrite", False)),
        backup=bool(opts.get("backup", True)),
        workspace=resolved_ws,
        confirm_destructive=bool(opts.get("confirm_destructive", False)),
    )


def execute_protocol(
    document: dict[str, Any] | str,
    *,
    selected_file: str | Path | None = None,
    workspace: Path | None = None,
    dry_run: bool = False,
    allow_destructive: bool = False,
    engine: EditEngine | None = None,
) -> dict[str, Any]:
    """Validate then execute PEP operations sequentially.

    Returns a structured result with per-operation outcomes. Stops on first failure
    unless a dry-run preview of remaining ops is still useful — we stop on failure.
    """
    selected = str(selected_file) if selected_file else None
    result = validate_protocol(document, selected_file=selected)
    if not result.ok or result.document is None:
        return {
            "success": False,
            "phase": "validation",
            "errors": result.errors,
            "warnings": result.warnings,
            "results": [],
        }

    doc = result.document
    if result.requires_confirmation and not allow_destructive:
        opts = doc.get("options") or {}
        if not opts.get("confirm_destructive") and not opts.get("overwrite"):
            return {
                "success": False,
                "phase": "confirmation",
                "errors": [
                    "Destructive or overwrite operations require user confirmation. "
                    "Re-submit with allow_destructive=true / options.confirm_destructive=true."
                ],
                "warnings": result.warnings,
                "requires_confirmation": True,
                "document": doc,
                "results": [],
            }

    eng = engine or EditEngine(workspace=workspace)
    base_opts = _options_from_doc(doc, force_dry_run=dry_run, workspace=workspace)
    history: list[dict[str, Any]] = []
    current_file = selected

    for index, op in enumerate(doc["operations"]):
        module = op["module"]
        action = op["action"]
        params = dict(op.get("parameters") or {})
        try:
            paths = _resolve_inputs(op.get("input"), selected_file=current_file)
        except ValidationError as exc:
            history.append(
                {
                    "index": index,
                    "module": module,
                    "action": action,
                    "success": False,
                    "error": str(exc),
                }
            )
            return {
                "success": False,
                "phase": "execution",
                "errors": [str(exc)],
                "warnings": result.warnings,
                "results": history,
            }

        op_opts = EditOptions(
            dry_run=base_opts.dry_run,
            overwrite=base_opts.overwrite,
            backup=base_opts.backup,
            workspace=base_opts.workspace,
            confirm_destructive=base_opts.confirm_destructive or allow_destructive,
            output=Path(op["output"]) if op.get("output") else None,
        )

        edit_result = eng.edit(module, action, paths, options=op_opts, **params)
        entry = {
            "index": index,
            "id": op.get("id"),
            "module": module,
            "action": action,
            **edit_result.to_dict(),
        }
        history.append(entry)

        if not edit_result.success:
            return {
                "success": False,
                "phase": "execution",
                "errors": [edit_result.error or edit_result.message or "Operation failed"],
                "warnings": result.warnings,
                "results": history,
                "stopped_at": index,
            }

        # Chain: next selected_file becomes last output when present.
        if edit_result.output_path and not op_opts.dry_run:
            current_file = edit_result.output_path

    return {
        "success": True,
        "phase": "complete",
        "errors": [],
        "warnings": result.warnings,
        "results": history,
        "final_output": history[-1].get("output_path") if history else None,
        "dry_run": base_opts.dry_run,
    }


def dry_run_protocol(
    document: dict[str, Any] | str,
    *,
    selected_file: str | Path | None = None,
    workspace: Path | None = None,
    engine: EditEngine | None = None,
) -> dict[str, Any]:
    """Preview protocol execution without writing files."""
    return execute_protocol(
        document,
        selected_file=selected_file,
        workspace=workspace,
        dry_run=True,
        allow_destructive=True,  # dry-run never writes; confirmation still logged as warnings
        engine=engine,
    )
