"""PDF module tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from paramedit.types import EditOptions

fitz = pytest.importorskip("fitz")


@pytest.fixture
def sample_pdf(tmp_workspace: Path) -> Path:
    path = tmp_workspace / "sample.pdf"
    doc = fitz.open()
    for text in ("Page One", "Page Two", "Page Three"):
        page = doc.new_page()
        page.insert_text((72, 72), text, fontsize=16)
    doc.save(str(path))
    doc.close()
    return path


def test_merge(engine, sample_pdf: Path, opts: EditOptions, tmp_workspace: Path) -> None:
    other = tmp_workspace / "other.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Other", fontsize=16)
    doc.save(str(other))
    doc.close()
    out = tmp_workspace / "merged.pdf"
    opts.output = out
    result = engine.edit("pdf", "merge", [sample_pdf, other], options=opts)
    assert result.success
    with fitz.open(str(out)) as merged:
        assert merged.page_count == 4


def test_extract_pages(engine, sample_pdf: Path, opts: EditOptions) -> None:
    result = engine.edit("pdf", "extract_pages", [sample_pdf], options=opts, pages="1,3")
    assert result.success
    with fitz.open(result.output_path) as doc:
        assert doc.page_count == 2
        assert "Page One" in doc[0].get_text()


def test_rotate(engine, sample_pdf: Path, opts: EditOptions) -> None:
    result = engine.edit("pdf", "rotate", [sample_pdf], options=opts, degrees=90)
    assert result.success
    with fitz.open(result.output_path) as doc:
        assert doc[0].rotation == 90


def test_extract_text(engine, sample_pdf: Path, opts: EditOptions) -> None:
    result = engine.edit("pdf", "extract_text", [sample_pdf], options=opts)
    assert result.success
    text = Path(result.output_path).read_text(encoding="utf-8")
    assert "Page One" in text
    assert "Page Two" in text


def test_watermark(engine, sample_pdf: Path, opts: EditOptions) -> None:
    result = engine.edit("pdf", "watermark", [sample_pdf], options=opts, text="DRAFT")
    assert result.success
    assert Path(result.output_path).stat().st_size > 0
