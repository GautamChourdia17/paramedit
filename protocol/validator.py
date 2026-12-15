"""ParamEdit Protocol (PEP) validation — schema + safety constraints."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.json"

# Forbidden parameter / operation keys — never allow shell or code execution.
FORBIDDEN_KEYS = frozenset(
    {
        "shell",
        "command",
        "cmd",
        "exec",
        "execute",
        "eval",
        "system",
        "subprocess",
        "popen",
        "__import__",
        "import",
        "os",
        "sys",
        "builtins",
        "environ",
        "env",
        "cookie",
        "cookies",
        "session",
        "authorization",
        "api_key",
        "apikey",
        "password",
        "token",
        "script",
        "javascript",
        "python",
        "bash",
        "powershell",
        "url_fetch",
        "upload",
        "http",
        "https",
        "webhook",
    }
)

FORBIDDEN_ACTION_NAMES = frozenset(
    {
        "shell",
        "exec",
        "execute_shell",
        "run_command",
        "eval",
        "system",
        "upload",
        "download",
        "fetch",
        "http_request",
    }
)

# Actions that rewrite originals or change many files — require confirmation.
DESTRUCTIVE_ACTIONS = frozenset(
    {
        "search_replace",
        "refactor_rename",
        "write",
        "patch",
        "clean",
        "remove_bg",
    }
)

ALLOWED_MODULES = frozenset(
    {
        "image",
        "video",
        "audio",
        "document",
        "pdf",
        "spreadsheet",
        "presentation",
        "code",
    }
)

# Known actions per module (must stay in sync with EditModule.capabilities()).
KNOWN_ACTIONS: dict[str, frozenset[str]] = {
    "image": frozenset(
        {
            "resize",
            "crop",
            "rotate",
            "compress",
            "adjust",
            "convert",
            "watermark",
            "overlay",
            "combine",
            "filter",
            "remove_bg",
            "transparent_png",
        }
    ),
    "video": frozenset(
        {
            "trim",
            "split",
            "merge",
            "speed",
            "audio_extract",
            "music",
            "subtitle",
            "text",
            "aspect",
            "compress",
            "thumbnail",
            "transition",
            "effect",
        }
    ),
    "audio": frozenset(
        {
            "trim",
            "merge",
            "denoise",
            "normalize",
            "fade",
            "speed",
            "pitch",
            "convert",
            "waveform",
            "transcribe",
        }
    ),
    "document": frozenset(
        {
            "create",
            "replace",
            "add_heading",
            "add_paragraph",
            "add_table",
            "add_image",
            "set_style",
            "report",
            "to_pdf",
        }
    ),
    "pdf": frozenset(
        {
            "merge",
            "split",
            "extract_pages",
            "rearrange",
            "rotate",
            "watermark",
            "annotate",
            "extract_text",
            "extract_images",
            "fill_form",
            "compress",
        }
    ),
    "spreadsheet": frozenset(
        {
            "create",
            "write_cells",
            "formula",
            "format",
            "table",
            "chart",
            "clean",
            "import_csv",
            "export_csv",
        }
    ),
    "presentation": frozenset(
        {
            "create",
            "add_slide",
            "remove_slide",
            "set_text",
            "add_image",
            "add_shape",
            "add_table",
            "add_chart",
            "theme",
        }
    ),
    "code": frozenset(
        {
            "read",
            "write",
            "patch",
            "search_replace",
            "refactor_rename",
            "syntax_check",
            "diff",
            "format",
            "backup",
        }
    ),
}

PATH_TRAVERSAL = re.compile(r"(^|/|\\)\.\.(/|\\|$)")
ABSOLUTE_URI = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
ACTION_RE = re.compile(r"^[a-z][a-z0-9_]*$")


class ValidationError(ValueError):
    """Raised when a PEP document fails validation."""


@dataclass
class ValidationResult:
    ok: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    document: dict[str, Any] | None = None
    requires_confirmation: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "errors": self.errors,
            "warnings": self.warnings,
            "requires_confirmation": self.requires_confirmation,
            "document": self.document,
        }


def load_schema() -> dict[str, Any]:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def discover_capabilities() -> dict[str, Any]:
    """Capability discovery for AI assistants and the web UI."""
    modules = []
    for name, actions in sorted(KNOWN_ACTIONS.items()):
        modules.append(
            {
                "module": name,
                "actions": sorted(actions),
                "destructive_actions": sorted(a for a in actions if a in DESTRUCTIVE_ACTIONS),
            }
        )
    return {
        "protocol_version": "1.0",
        "modules": modules,
        "forbidden_keys": sorted(FORBIDDEN_KEYS),
        "notes": [
            "Never emit shell commands or executable code.",
            "Use selected_file for the UI-selected path.",
            "Prefer non-destructive edits (omit overwrite).",
            "Set options.confirm_destructive=true only after user approval.",
        ],
    }


def _walk_forbidden_keys(obj: Any, path: str, errors: list[str]) -> None:
    if isinstance(obj, dict):
        for key, value in obj.items():
            key_l = str(key).lower()
            if key_l in FORBIDDEN_KEYS:
                errors.append(f"Forbidden key '{key}' at {path}")
            _walk_forbidden_keys(value, f"{path}.{key}", errors)
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            _walk_forbidden_keys(item, f"{path}[{i}]", errors)


def _check_path_safety(value: str, field_name: str, errors: list[str]) -> None:
    if value == "selected_file":
        return
    if PATH_TRAVERSAL.search(value):
        errors.append(f"Path traversal rejected in {field_name}: {value!r}")
    if ABSOLUTE_URI.match(value) and not value.startswith(("file:",)):
        # Reject http(s), data:, etc. Local absolute paths are ok when workspace-guarded later.
        if value.lower().startswith(("http://", "https://", "ftp://", "data:", "javascript:")):
            errors.append(f"Remote / unsafe URI rejected in {field_name}: {value!r}")
    if "\x00" in value:
        errors.append(f"Null byte rejected in {field_name}")


def _validate_operation(op: dict[str, Any], index: int, errors: list[str], warnings: list[str]) -> bool:
    """Return True if this op requires confirmation."""
    needs_confirm = bool(op.get("requires_confirmation"))
    prefix = f"operations[{index}]"
    module = op.get("module")
    action = op.get("action")

    if module not in ALLOWED_MODULES:
        errors.append(f"{prefix}.module must be one of {sorted(ALLOWED_MODULES)}")
        return needs_confirm

    if not isinstance(action, str) or not ACTION_RE.match(action):
        errors.append(f"{prefix}.action must match ^[a-z][a-z0-9_]*$")
        return needs_confirm

    if action in FORBIDDEN_ACTION_NAMES:
        errors.append(f"{prefix}.action '{action}' is forbidden")
        return needs_confirm

    known = KNOWN_ACTIONS.get(str(module), frozenset())
    if action not in known:
        errors.append(
            f"{prefix}.action '{action}' is not a known action for module '{module}'. "
            f"Allowed: {sorted(known)}"
        )

    if action in DESTRUCTIVE_ACTIONS:
        needs_confirm = True
        warnings.append(
            f"{prefix}: action '{action}' is destructive and requires user confirmation."
        )

    raw_input = op.get("input")
    if raw_input is not None:
        if isinstance(raw_input, str):
            _check_path_safety(raw_input, f"{prefix}.input", errors)
        elif isinstance(raw_input, list):
            for i, item in enumerate(raw_input):
                if not isinstance(item, str):
                    errors.append(f"{prefix}.input[{i}] must be a string")
                else:
                    _check_path_safety(item, f"{prefix}.input[{i}]", errors)
        else:
            errors.append(f"{prefix}.input must be a string or array of strings")

    if "output" in op and op["output"] is not None:
        if not isinstance(op["output"], str):
            errors.append(f"{prefix}.output must be a string")
        else:
            _check_path_safety(op["output"], f"{prefix}.output", errors)

    params = op.get("parameters") or {}
    if not isinstance(params, dict):
        errors.append(f"{prefix}.parameters must be an object")
    else:
        _walk_forbidden_keys(params, f"{prefix}.parameters", errors)

    return needs_confirm


def validate_protocol(
    document: dict[str, Any] | str | Path,
    *,
    selected_file: str | None = None,
    strict_jsonschema: bool = True,
) -> ValidationResult:
    """Validate a PEP document. Never executes anything."""
    errors: list[str] = []
    warnings: list[str] = []

    if isinstance(document, Path):
        try:
            document = json.loads(document.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            return ValidationResult(ok=False, errors=[f"Failed to load document: {exc}"])
    elif isinstance(document, str):
        try:
            document = json.loads(document)
        except json.JSONDecodeError as exc:
            return ValidationResult(ok=False, errors=[f"Invalid JSON: {exc}"])

    if not isinstance(document, dict):
        return ValidationResult(ok=False, errors=["Protocol root must be a JSON object"])

    # Strip accidental markdown fences if callers forgot — reject instead of silently fixing
    # (security: never execute partially parsed AI chatter).
    if "version" not in document or "operations" not in document:
        errors.append("Missing required fields: version and operations")

    if document.get("version") != "1.0":
        errors.append('version must be exactly "1.0"')

    if strict_jsonschema:
        try:
            import jsonschema

            jsonschema.validate(instance=document, schema=load_schema())
        except ImportError:
            warnings.append("jsonschema not installed; using built-in validation only")
        except Exception as exc:  # jsonschema.ValidationError
            errors.append(f"Schema validation: {exc}")

    _walk_forbidden_keys(document, "$", errors)

    options = document.get("options") or {}
    if not isinstance(options, dict):
        errors.append("options must be an object")
        options = {}
    else:
        _walk_forbidden_keys(options, "options", errors)
        if options.get("workspace"):
            _check_path_safety(str(options["workspace"]), "options.workspace", errors)

    ops = document.get("operations")
    needs_any_confirm = False
    if not isinstance(ops, list) or not ops:
        errors.append("operations must be a non-empty array")
    else:
        if len(ops) > 50:
            errors.append("operations exceeds maximum of 50")
        for i, op in enumerate(ops):
            if not isinstance(op, dict):
                errors.append(f"operations[{i}] must be an object")
                continue
            if _validate_operation(op, i, errors, warnings):
                needs_any_confirm = True
            # Resolve selected_file presence
            raw_in = op.get("input")
            uses_selected = raw_in == "selected_file" or (
                isinstance(raw_in, list) and "selected_file" in raw_in
            )
            if uses_selected and not selected_file:
                warnings.append(
                    f"operations[{i}] references selected_file; provide a selected file before execute."
                )

    if options.get("overwrite") or options.get("confirm_destructive"):
        needs_any_confirm = True

    if needs_any_confirm and not options.get("confirm_destructive") and not options.get("overwrite"):
        warnings.append(
            "Destructive or overwrite operations detected. "
            "Set options.confirm_destructive=true after user approval."
        )

    ok = not errors
    return ValidationResult(
        ok=ok,
        errors=errors,
        warnings=warnings,
        document=document if ok else document,
        requires_confirmation=needs_any_confirm,
    )


def extract_json_payload(text: str) -> dict[str, Any]:
    """Extract a PEP JSON object from AI chatbot response text.

    Supports fenced ```json blocks or the first top-level {...} object.
    Does not execute content.
    """
    stripped = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", stripped, re.DOTALL | re.IGNORECASE)
    if fence:
        return json.loads(fence.group(1))

    start = stripped.find("{")
    end = stripped.rfind("}")
    if start >= 0 and end > start:
        return json.loads(stripped[start : end + 1])

    raise ValidationError("No JSON object found in AI response")
