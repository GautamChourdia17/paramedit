"""ParamEdit Protocol (PEP) validation and execution tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image

from protocol.executor import dry_run_protocol, execute_protocol
from protocol.validator import (
    discover_capabilities,
    extract_json_payload,
    validate_protocol,
)


@pytest.fixture()
def sample_png(tmp_path: Path) -> Path:
    path = tmp_path / "sample.png"
    Image.new("RGB", (64, 48), color=(20, 120, 200)).save(path)
    return path


def test_discover_capabilities_lists_modules():
    caps = discover_capabilities()
    modules = {m["module"] for m in caps["modules"]}
    assert "image" in modules
    assert "pdf" in modules
    assert caps["protocol_version"] == "1.0"


def test_validate_example_image_resize():
    example = Path(__file__).resolve().parents[1] / "protocol" / "examples" / "image_resize.json"
    result = validate_protocol(example, selected_file="/tmp/x.png")
    assert result.ok, result.errors
    assert result.document["version"] == "1.0"


def test_reject_shell_keys():
    doc = {
        "version": "1.0",
        "operations": [
            {
                "module": "image",
                "action": "resize",
                "input": "selected_file",
                "parameters": {"width": 10, "shell": "rm -rf /"},
            }
        ],
    }
    result = validate_protocol(doc, selected_file="/tmp/x.png")
    assert not result.ok
    assert any("Forbidden" in e for e in result.errors)


def test_reject_unknown_action():
    doc = {
        "version": "1.0",
        "operations": [
            {
                "module": "image",
                "action": "teleport",
                "input": "selected_file",
                "parameters": {},
            }
        ],
    }
    result = validate_protocol(doc)
    assert not result.ok


def test_reject_path_traversal():
    doc = {
        "version": "1.0",
        "operations": [
            {
                "module": "code",
                "action": "read",
                "input": "../../etc/passwd",
                "parameters": {},
            }
        ],
    }
    result = validate_protocol(doc)
    assert not result.ok
    assert any("traversal" in e.lower() for e in result.errors)


def test_extract_json_from_chatgpt_fence():
    text = """Sure! Here you go:

```json
{"version":"1.0","operations":[{"module":"image","action":"resize","input":"selected_file","parameters":{"width":100}}]}
```
"""
    doc = extract_json_payload(text)
    assert doc["version"] == "1.0"


def test_execute_image_resize(sample_png: Path, tmp_path: Path):
    doc = {
        "version": "1.0",
        "options": {"overwrite": False, "backup": True},
        "operations": [
            {
                "module": "image",
                "action": "resize",
                "input": "selected_file",
                "parameters": {"width": 32, "height": 24},
            }
        ],
    }
    out = execute_protocol(doc, selected_file=sample_png, workspace=tmp_path)
    assert out["success"], out
    final = Path(out["final_output"])
    assert final.exists()
    with Image.open(final) as im:
        assert im.size == (32, 24)


def test_dry_run_does_not_write(sample_png: Path, tmp_path: Path):
    before = list(tmp_path.glob("*"))
    doc = json.loads(
        (Path(__file__).resolve().parents[1] / "protocol" / "examples" / "image_resize.json").read_text()
    )
    out = dry_run_protocol(doc, selected_file=sample_png, workspace=tmp_path)
    assert out["success"], out
    assert out.get("dry_run") is True
    # Original remains; no new edited sibling required from dry-run write
    assert sample_png.exists()
    # Workspace should not gain a real edited file from dry-run (engine may still report path)
    edited = list(tmp_path.glob("*_edited*"))
    assert edited == [] or all(p in before for p in edited)


def test_confirmation_blocks_destructive():
    doc = {
        "version": "1.0",
        "options": {"overwrite": False},
        "operations": [
            {
                "module": "code",
                "action": "search_replace",
                "input": "selected_file",
                "parameters": {"find": "a", "replace": "b"},
            }
        ],
    }
    out = execute_protocol(doc, selected_file="/tmp/x.py", allow_destructive=False)
    assert not out["success"]
    assert out["phase"] == "confirmation"
