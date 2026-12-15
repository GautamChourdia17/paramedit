"""CLI / engine smoke tests."""

from __future__ import annotations

from click.testing import CliRunner

from paramedit.cli import main
from paramedit.engine import EditEngine


def test_doctor_json() -> None:
    runner = CliRunner()
    result = runner.invoke(main, ["--json", "doctor"])
    assert result.exit_code == 0
    assert "version" in result.output


def test_capabilities() -> None:
    runner = CliRunner()
    result = runner.invoke(main, ["--json", "capabilities"])
    assert result.exit_code == 0
    assert "image" in result.output


def test_engine_detect_module(tmp_path) -> None:
    engine = EditEngine(workspace=tmp_path)
    assert engine.detect_module("a.png") == "image"
    assert engine.detect_module("a.pdf") == "pdf"
    assert engine.detect_module("a.py") == "code"
