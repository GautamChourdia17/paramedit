"""Audio/video tests using FFmpeg when available."""

from __future__ import annotations

from pathlib import Path

import pytest

from paramedit.types import EditOptions
from paramedit.utils.subprocess_safe import run_command, which_allowed

pytestmark = pytest.mark.skipif(
    not which_allowed("ffmpeg"), reason="ffmpeg not installed"
)


@pytest.fixture
def tone_wav(tmp_workspace: Path) -> Path:
    path = tmp_workspace / "tone.wav"
    result = run_command(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=2",
            str(path),
        ],
        timeout=60,
    )
    assert result.ok, result.stderr
    return path


@pytest.fixture
def clip_mp4(tmp_workspace: Path, tone_wav: Path) -> Path:
    path = tmp_workspace / "clip.mp4"
    result = run_command(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=blue:s=320x240:d=2",
            "-i",
            str(tone_wav),
            "-shortest",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(path),
        ],
        timeout=120,
    )
    assert result.ok, result.stderr
    return path


def test_audio_trim(engine, tone_wav: Path, opts: EditOptions) -> None:
    result = engine.edit("audio", "trim", [tone_wav], options=opts, start="0", duration="1")
    assert result.success
    assert Path(result.output_path).stat().st_size > 0


def test_audio_normalize(engine, tone_wav: Path, opts: EditOptions) -> None:
    result = engine.edit("audio", "normalize", [tone_wav], options=opts)
    assert result.success
    assert Path(result.output_path).exists()


def test_audio_waveform(engine, tone_wav: Path, opts: EditOptions) -> None:
    result = engine.edit("audio", "waveform", [tone_wav], options=opts)
    assert result.success
    out = Path(result.output_path)
    assert out.suffix.lower() == ".png"
    assert out.stat().st_size > 0


def test_video_trim_and_thumbnail(engine, clip_mp4: Path, opts: EditOptions) -> None:
    trimmed = engine.edit(
        "video", "trim", [clip_mp4], options=opts, start="0", duration="1"
    )
    assert trimmed.success
    assert Path(trimmed.output_path).stat().st_size > 0

    thumb = engine.edit(
        "video",
        "thumbnail",
        [clip_mp4],
        options=EditOptions(workspace=opts.workspace),
        at="00:00:00.5",
    )
    assert thumb.success
    assert Path(thumb.output_path).suffix.lower() in {".jpg", ".jpeg", ".png"}


def test_video_inspect(engine, clip_mp4: Path) -> None:
    info = engine.inspect(clip_mp4)
    assert info.module == "video"
    assert info.details.get("duration", 0) > 0
