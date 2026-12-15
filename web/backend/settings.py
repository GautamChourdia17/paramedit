"""Local settings for optional AI modes — never mandatory."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

DEFAULT_SETTINGS: dict[str, Any] = {
    "theme": "system",
    "telemetry": False,
    "workspace": None,
    "ai_mode": "bridge",  # bridge | local | api
    "assistant": "chatgpt",
    "local_ai": {
        "base_url": "http://127.0.0.1:11434/v1",
        "model": "llama3.2",
        "provider": "ollama",  # ollama | lmstudio | openai_compatible
    },
    "api": {
        "base_url": "",
        "model": "",
        # API key is stored separately in .paramedit/secrets.json when user opts in
    },
}


def settings_dir(workspace: Path | None = None) -> Path:
    root = workspace or Path.home() / ".paramedit"
    root.mkdir(parents=True, exist_ok=True)
    return root


def load_settings(workspace: Path | None = None) -> dict[str, Any]:
    path = settings_dir(workspace) / "web_settings.json"
    data = dict(DEFAULT_SETTINGS)
    if path.exists():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data.update(loaded)
        except (OSError, json.JSONDecodeError):
            pass
    data["telemetry"] = False  # always force-off unless explicitly re-enabled later
    return data


def save_settings(settings: dict[str, Any], workspace: Path | None = None) -> dict[str, Any]:
    path = settings_dir(workspace) / "web_settings.json"
    clean = dict(DEFAULT_SETTINGS)
    clean.update({k: v for k, v in settings.items() if k != "api_key"})
    clean["telemetry"] = False
    path.write_text(json.dumps(clean, indent=2), encoding="utf-8")
    return clean


def secrets_path(workspace: Path | None = None) -> Path:
    return settings_dir(workspace) / "secrets.json"


def load_api_key(workspace: Path | None = None) -> str | None:
    env = os.environ.get("PARAMEDIT_API_KEY")
    if env:
        return env
    path = secrets_path(workspace)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        key = data.get("api_key")
        return str(key) if key else None
    except (OSError, json.JSONDecodeError):
        return None


def save_api_key(api_key: str | None, workspace: Path | None = None) -> None:
    path = secrets_path(workspace)
    if not api_key:
        if path.exists():
            path.unlink()
        return
    path.write_text(json.dumps({"api_key": api_key}, indent=2), encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass
