"""Local web API tests — Free chatbot bridge requires no API key."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient

from web.backend.app import app


@pytest.fixture()
def isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Keep settings/uploads under the test tmp dir (never write ~/.paramedit)."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))  # Windows
    return home


@pytest.fixture()
def client(isolated_home: Path) -> TestClient:
    return TestClient(app)


@pytest.fixture()
def png_bytes(tmp_path: Path) -> tuple[Path, bytes]:
    path = tmp_path / "web.png"
    Image.new("RGB", (40, 30), color=(200, 80, 40)).save(path)
    return path, path.read_bytes()


def test_health_no_telemetry(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["ok"] is True
    assert data["telemetry"] is False


def test_bridge_prompt_requires_no_api_key(client: TestClient, png_bytes):
    _path, data = png_bytes
    up = client.post(
        "/api/upload",
        files={"file": ("web.png", data, "image/png")},
    )
    assert up.status_code == 200
    uploaded = up.json()["path"]

    res = client.post(
        "/api/bridge/prompt",
        json={
            "instruction": "Resize to 20x15",
            "path": uploaded,
            "assistant": "chatgpt",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert "ParamEdit Protocol" in body["prompt"] or "version" in body["prompt"]
    assert "No API key" in body["help"]["note"] or "subscription" in body["help"]["note"].lower()


def test_pep_validate_and_execute(client: TestClient, png_bytes):
    _path, data = png_bytes
    up = client.post("/api/upload", files={"file": ("web.png", data, "image/png")})
    uploaded = up.json()["path"]

    pep = {
        "version": "1.0",
        "options": {"overwrite": False},
        "operations": [
            {
                "module": "image",
                "action": "resize",
                "input": "selected_file",
                "parameters": {"width": 20, "height": 15},
            }
        ],
    }
    val = client.post(
        "/api/pep/validate",
        json={"text": json.dumps(pep), "selected_path": uploaded},
    )
    assert val.status_code == 200
    assert val.json()["ok"] is True

    exe = client.post(
        "/api/pep/execute",
        json={"document": pep, "selected_path": uploaded, "allow_destructive": False},
    )
    assert exe.status_code == 200
    out = exe.json()
    assert out["success"] is True, out
    assert out["final_output"]
    assert Path(out["final_output"]).exists()


def test_settings_force_telemetry_off(client: TestClient):
    res = client.put(
        "/api/settings",
        json={"settings": {"telemetry": True, "ai_mode": "bridge"}, "api_key": None},
    )
    assert res.status_code == 200
    assert res.json()["settings"]["telemetry"] is False
