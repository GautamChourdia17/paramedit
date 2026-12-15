"""Document, spreadsheet, presentation tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from paramedit.types import EditOptions


def test_document_create_and_replace(engine, opts: EditOptions, tmp_workspace: Path) -> None:
    pytest.importorskip("docx")
    out = tmp_workspace / "doc.docx"
    opts.output = out
    created = engine.edit("document", "create", [], options=opts, title="Hello", text="Alpha Beta")
    assert created.success and out.exists()

    opts2 = EditOptions(workspace=tmp_workspace)
    replaced = engine.edit(
        "document", "replace", [out], options=opts2, find="Beta", replace="Gamma"
    )
    assert replaced.success
    from docx import Document

    doc = Document(replaced.output_path)
    texts = "\n".join(p.text for p in doc.paragraphs)
    assert "Gamma" in texts
    assert "Beta" not in texts


def test_spreadsheet_create_formula_csv(engine, opts: EditOptions, tmp_workspace: Path) -> None:
    pytest.importorskip("openpyxl")
    pytest.importorskip("pandas")
    out = tmp_workspace / "book.xlsx"
    opts.output = out
    created = engine.edit(
        "spreadsheet",
        "create",
        [],
        options=opts,
        data=[["Name", "Value"], ["A", 1], ["B", 2]],
    )
    assert created.success

    opts2 = EditOptions(workspace=tmp_workspace)
    formula = engine.edit(
        "spreadsheet", "formula", [out], options=opts2, cell="B4", formula="=SUM(B2:B3)"
    )
    assert formula.success

    csv_out = engine.edit("spreadsheet", "export_csv", [out], options=EditOptions(workspace=tmp_workspace))
    assert csv_out.success
    assert "Name" in Path(csv_out.output_path).read_text(encoding="utf-8")


def test_presentation_create_add_slide(engine, opts: EditOptions, tmp_workspace: Path) -> None:
    pytest.importorskip("pptx")
    out = tmp_workspace / "deck.pptx"
    opts.output = out
    created = engine.edit(
        "presentation",
        "create",
        [],
        options=opts,
        title="ParamEdit",
        subtitle="Param Web Solutions",
    )
    assert created.success and out.exists()
    added = engine.edit(
        "presentation",
        "add_slide",
        [out],
        options=EditOptions(workspace=tmp_workspace),
        title="Slide 2",
        body="Body text",
    )
    assert added.success
    from pptx import Presentation

    prs = Presentation(added.output_path)
    assert len(prs.slides) >= 2
