"""Code module tests."""

from __future__ import annotations

from pathlib import Path

from paramedit.types import EditOptions


def test_patch_and_syntax(engine, opts: EditOptions, tmp_workspace: Path) -> None:
    src = tmp_workspace / "sample.py"
    src.write_text("def greet(name):\n    return f'hi {name}'\n", encoding="utf-8")
    result = engine.edit(
        "code",
        "patch",
        [src],
        options=opts,
        old="hi {name}",
        new="hello {name}",
    )
    assert result.success
    text = Path(result.output_path).read_text(encoding="utf-8")
    assert "hello {name}" in text

    check = engine.edit("code", "syntax_check", [Path(result.output_path)], options=opts)
    assert check.success


def test_syntax_error_detected(engine, opts: EditOptions, tmp_workspace: Path) -> None:
    src = tmp_workspace / "bad.py"
    src.write_text("def broken(\n", encoding="utf-8")
    result = engine.edit("code", "syntax_check", [src], options=opts)
    assert result.success is False
    assert result.details.get("errors")


def test_diff(engine, opts: EditOptions, tmp_workspace: Path) -> None:
    a = tmp_workspace / "a.txt"
    b = tmp_workspace / "b.txt"
    a.write_text("one\n", encoding="utf-8")
    b.write_text("two\n", encoding="utf-8")
    result = engine.edit("code", "diff", [a, b], options=opts)
    assert result.success
    assert "-one" in result.details["diff"]
    assert "+two" in result.details["diff"]


def test_search_replace(engine, opts: EditOptions, tmp_workspace: Path) -> None:
    f1 = tmp_workspace / "x.txt"
    f2 = tmp_workspace / "y.txt"
    f1.write_text("foo bar", encoding="utf-8")
    f2.write_text("foo baz", encoding="utf-8")
    result = engine.edit(
        "code",
        "search_replace",
        [tmp_workspace],
        options=opts,
        find="foo",
        replace="qux",
        glob="*.txt",
    )
    assert result.success
    assert "qux" in f1.read_text(encoding="utf-8")
    assert "qux" in f2.read_text(encoding="utf-8")
