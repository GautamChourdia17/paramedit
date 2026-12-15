"""Image module tests — verify actual output files."""

from __future__ import annotations

from pathlib import Path

import pytest

from paramedit.types import EditOptions

pil = pytest.importorskip("PIL")
from PIL import Image  # noqa: E402


@pytest.fixture
def photo(tmp_workspace: Path) -> Path:
    path = tmp_workspace / "photo.png"
    Image.new("RGB", (100, 80), color=(10, 20, 30)).save(path)
    return path


def test_resize(engine, photo: Path, opts: EditOptions) -> None:
    result = engine.edit("image", "resize", [photo], options=opts, width=50)
    assert result.success
    out = Path(result.output_path)
    assert out.exists()
    with Image.open(out) as im:
        assert im.size == (50, 40)


def test_rotate(engine, photo: Path, opts: EditOptions) -> None:
    result = engine.edit("image", "rotate", [photo], options=opts, degrees=90)
    assert result.success
    with Image.open(result.output_path) as im:
        assert im.size == (80, 100)


def test_filter_grayscale(engine, photo: Path, opts: EditOptions) -> None:
    result = engine.edit("image", "filter", [photo], options=opts, filter="grayscale")
    assert result.success
    assert Path(result.output_path).exists()


def test_convert_png(engine, photo: Path, opts: EditOptions) -> None:
    result = engine.edit("image", "convert", [photo], options=opts, format="jpg")
    assert result.success
    assert Path(result.output_path).suffix.lower() in {".jpg", ".jpeg"}
    assert Path(result.output_path).stat().st_size > 0


def test_combine(engine, photo: Path, opts: EditOptions, tmp_workspace: Path) -> None:
    other = tmp_workspace / "other.png"
    Image.new("RGB", (100, 80), color=(200, 0, 0)).save(other)
    result = engine.edit("image", "combine", [photo, other], options=opts, direction="horizontal")
    assert result.success
    with Image.open(result.output_path) as im:
        assert im.size == (200, 80)


def test_watermark(engine, photo: Path, opts: EditOptions) -> None:
    result = engine.edit("image", "watermark", [photo], options=opts, text="ParamEdit")
    assert result.success
    assert Path(result.output_path).exists()


def test_dry_run(engine, photo: Path, tmp_workspace: Path) -> None:
    opts = EditOptions(workspace=tmp_workspace, dry_run=True)
    result = engine.edit("image", "resize", [photo], options=opts, width=10)
    assert result.success and result.dry_run
    assert not Path(result.output_path).exists() or Path(result.output_path) == photo
