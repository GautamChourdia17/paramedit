"""Audio editing via FFmpeg (+ optional pydub / whisper)."""

from __future__ import annotations

import json
import struct
import wave
from pathlib import Path
from typing import Any

from paramedit.modules.base import EditModule
from paramedit.types import Capability, EditOptions, EditResult, FileInfo
from paramedit.utils.deps import require_module
from paramedit.utils.subprocess_safe import run_command, which_allowed


class AudioModule(EditModule):
    name = "audio"

    def capabilities(self) -> list[Capability]:
        ff = "supported" if which_allowed("ffmpeg") else "unsupported"
        req = ["ffmpeg"]
        return [
            Capability("trim", self.name, "Trim audio by start/end", status=ff, requires=req),
            Capability("merge", self.name, "Concatenate audio files", status=ff, requires=req),
            Capability("denoise", self.name, "Reduce background noise", status=ff, requires=req),
            Capability("normalize", self.name, "Normalize loudness", status=ff, requires=req),
            Capability("fade", self.name, "Fade in / fade out", status=ff, requires=req),
            Capability("speed", self.name, "Change speed", status=ff, requires=req),
            Capability("pitch", self.name, "Change pitch without duration shift", status=ff, requires=req),
            Capability("convert", self.name, "Convert audio format", status=ff, requires=req),
            Capability("waveform", self.name, "Generate waveform preview PNG", status=ff, requires=req),
            Capability(
                "transcribe",
                self.name,
                "Local Whisper transcription",
                status="experimental",
                requires=["whisper"],
            ),
        ]

    def _ensure_ffmpeg(self) -> str | None:
        if not which_allowed("ffmpeg"):
            return "FFmpeg not found. Install: brew install ffmpeg"
        return None

    def inspect(self, path: Path) -> FileInfo:
        details: dict[str, Any] = {}
        if which_allowed("ffprobe"):
            result = run_command(
                [
                    "ffprobe",
                    "-v",
                    "quiet",
                    "-print_format",
                    "json",
                    "-show_format",
                    "-show_streams",
                    str(path),
                ],
                timeout=60,
            )
            if result.ok:
                data = json.loads(result.stdout or "{}")
                fmt = data.get("format", {})
                audio = next(
                    (s for s in data.get("streams", []) if s.get("codec_type") == "audio"),
                    {},
                )
                details = {
                    "duration": float(fmt.get("duration") or 0),
                    "bit_rate": fmt.get("bit_rate"),
                    "codec": audio.get("codec_name"),
                    "sample_rate": audio.get("sample_rate"),
                    "channels": audio.get("channels"),
                }
        return FileInfo(
            path=str(path),
            exists=True,
            size_bytes=path.stat().st_size,
            mime_hint="audio/" + path.suffix.lstrip(".").lower(),
            module=self.name,
            details=details,
        )

    def edit(self, operation: str, paths: list[Path], options: EditOptions, **kwargs: Any) -> EditResult:
        op = operation.lower().replace("-", "_")
        if op != "transcribe":
            err = self._ensure_ffmpeg()
            if err:
                return EditResult(
                    success=False,
                    operation=operation,
                    module=self.name,
                    input_paths=[str(p) for p in paths],
                    output_path=None,
                    error=err,
                )
        handlers = {
            "trim": self._trim,
            "merge": self._merge,
            "denoise": self._denoise,
            "normalize": self._normalize,
            "fade": self._fade,
            "speed": self._speed,
            "pitch": self._pitch,
            "convert": self._convert,
            "waveform": self._waveform,
            "transcribe": self._transcribe,
        }
        if op not in handlers:
            return EditResult(
                success=False,
                operation=operation,
                module=self.name,
                input_paths=[str(p) for p in paths],
                output_path=None,
                error=f"Unknown audio operation: {operation}",
            )
        return handlers[op](paths, options, **kwargs)

    def _ff(self, argv: list[str], dry_run: bool) -> tuple[bool, str]:
        if dry_run:
            return True, "dry-run"
        result = run_command(argv, timeout=1800)
        return (True, "ok") if result.ok else (False, result.stderr.strip() or "ffmpeg failed")

    def _trim(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        start = str(kw.get("start", "0"))
        end = kw.get("end")
        duration = kw.get("duration")
        out, backup = self.prepare_output(src, options, tag="trim", operation="trim")
        argv = ["ffmpeg", "-y", "-ss", start, "-i", str(src)]
        if duration is not None:
            argv += ["-t", str(duration)]
        elif end is not None:
            argv += ["-to", str(end)]
        argv += ["-c", "copy", str(out)]
        if options.dry_run:
            return self.finish(
                operation="trim",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("trim", out),
            )
        ok, msg = self._ff(argv, False)
        return self.finish(
            operation="trim",
            paths=paths,
            output=out if ok else None,
            backup=backup if ok else None,
            options=options,
            success=ok,
            message="Trimmed audio" if ok else msg,
            error=None if ok else msg,
        )

    def _merge(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        if len(paths) < 2:
            return self.finish(
                operation="merge",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error="merge requires at least two audio files",
            )
        out = options.output or paths[0].with_name(f"{paths[0].stem}_merged{paths[0].suffix}")
        list_file = paths[0].parent / ".paramedit_audio_concat.txt"
        if options.dry_run:
            return self.finish(
                operation="merge",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("merge", out),
            )
        list_file.write_text(
            "".join(f"file '{p.resolve().as_posix()}'\n" for p in paths),
            encoding="utf-8",
        )
        try:
            ok, msg = self._ff(
                [
                    "ffmpeg",
                    "-y",
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    str(list_file),
                    "-c",
                    "copy",
                    str(out),
                ],
                False,
            )
        finally:
            if list_file.exists():
                list_file.unlink()
        return self.finish(
            operation="merge",
            paths=paths,
            output=out if ok else None,
            backup=None,
            options=options,
            success=ok,
            message=f"Merged {len(paths)} audio files" if ok else msg,
            error=None if ok else msg,
        )

    def _denoise(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        out, backup = self.prepare_output(src, options, tag="denoised", operation="denoise")
        # afftdn is CPU-friendly and widely available in FFmpeg builds.
        argv = ["ffmpeg", "-y", "-i", str(src), "-af", "afftdn=nf=-25", str(out)]
        if options.dry_run:
            return self.finish(
                operation="denoise",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("denoise", out),
            )
        ok, msg = self._ff(argv, False)
        return self.finish(
            operation="denoise",
            paths=paths,
            output=out if ok else None,
            backup=backup if ok else None,
            options=options,
            success=ok,
            message="Denoised audio" if ok else msg,
            error=None if ok else msg,
        )

    def _normalize(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        out, backup = self.prepare_output(src, options, tag="normalized", operation="normalize")
        argv = ["ffmpeg", "-y", "-i", str(src), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", str(out)]
        if options.dry_run:
            return self.finish(
                operation="normalize",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("normalize", out),
            )
        ok, msg = self._ff(argv, False)
        return self.finish(
            operation="normalize",
            paths=paths,
            output=out if ok else None,
            backup=backup if ok else None,
            options=options,
            success=ok,
            message="Normalized audio" if ok else msg,
            error=None if ok else msg,
        )

    def _fade(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        fade_in = float(kw.get("fade_in", kw.get("in", 1.0)))
        fade_out = float(kw.get("fade_out", kw.get("out", 1.0)))
        # Need duration for fade-out start; probe lightly.
        duration = float(kw.get("duration", 0) or 0)
        if duration <= 0 and which_allowed("ffprobe"):
            probe = run_command(
                [
                    "ffprobe",
                    "-v",
                    "quiet",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "default=noprint_wrappers=1:nokey=1",
                    str(src),
                ],
                timeout=30,
            )
            try:
                duration = float((probe.stdout or "0").strip() or 0)
            except ValueError:
                duration = 0
        start_out = max(duration - fade_out, 0) if duration > 0 else 0
        af = f"afade=t=in:st=0:d={fade_in},afade=t=out:st={start_out}:d={fade_out}"
        out, backup = self.prepare_output(src, options, tag="fade", operation="fade")
        argv = ["ffmpeg", "-y", "-i", str(src), "-af", af, str(out)]
        if options.dry_run:
            return self.finish(
                operation="fade",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("fade", out),
            )
        ok, msg = self._ff(argv, False)
        return self.finish(
            operation="fade",
            paths=paths,
            output=out if ok else None,
            backup=backup if ok else None,
            options=options,
            success=ok,
            message="Applied fade in/out" if ok else msg,
            error=None if ok else msg,
            details={"fade_in": fade_in, "fade_out": fade_out},
        )

    def _speed(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        factor = float(kw.get("speed", kw.get("factor", 1.25)))
        out, backup = self.prepare_output(src, options, tag="speed", operation="speed")
        remaining = factor
        filters: list[str] = []
        while remaining > 2.0:
            filters.append("atempo=2.0")
            remaining /= 2.0
        while remaining < 0.5:
            filters.append("atempo=0.5")
            remaining /= 0.5
        filters.append(f"atempo={remaining:.6f}")
        argv = ["ffmpeg", "-y", "-i", str(src), "-af", ",".join(filters), str(out)]
        if options.dry_run:
            return self.finish(
                operation="speed",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("speed", out),
            )
        ok, msg = self._ff(argv, False)
        return self.finish(
            operation="speed",
            paths=paths,
            output=out if ok else None,
            backup=backup if ok else None,
            options=options,
            success=ok,
            message=f"Speed set to {factor}x" if ok else msg,
            error=None if ok else msg,
        )

    def _pitch(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        semitones = float(kw.get("semitones", kw.get("pitch", 2)))
        factor = 2 ** (semitones / 12.0)
        out, backup = self.prepare_output(src, options, tag="pitch", operation="pitch")
        # asetrate + aresample keeps duration approximately via compensating tempo.
        af = f"asetrate=44100*{factor:.6f},aresample=44100,atempo={1/factor:.6f}"
        argv = ["ffmpeg", "-y", "-i", str(src), "-af", af, str(out)]
        if options.dry_run:
            return self.finish(
                operation="pitch",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("pitch", out),
            )
        ok, msg = self._ff(argv, False)
        return self.finish(
            operation="pitch",
            paths=paths,
            output=out if ok else None,
            backup=backup if ok else None,
            options=options,
            success=ok,
            message=f"Pitch shifted by {semitones} semitones" if ok else msg,
            error=None if ok else msg,
        )

    def _convert(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        fmt = str(kw.get("format", "mp3")).lower().lstrip(".")
        out, backup = self.prepare_output(
            src, options, suffix=f".{fmt}", tag="converted", operation="convert"
        )
        argv = ["ffmpeg", "-y", "-i", str(src), str(out)]
        if options.dry_run:
            return self.finish(
                operation="convert",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("convert", out),
            )
        ok, msg = self._ff(argv, False)
        return self.finish(
            operation="convert",
            paths=paths,
            output=out if ok else None,
            backup=backup if ok else None,
            options=options,
            success=ok,
            message=f"Converted to {fmt}" if ok else msg,
            error=None if ok else msg,
        )

    def _waveform(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        width = int(kw.get("width", 800))
        height = int(kw.get("height", 200))
        out, backup = self.prepare_output(
            src, options, suffix=".png", tag="waveform", operation="waveform"
        )
        argv = [
            "ffmpeg",
            "-y",
            "-i",
            str(src),
            "-filter_complex",
            f"aformat=channel_layouts=mono,showwavespic=s={width}x{height}:colors=0x4A90D9",
            "-frames:v",
            "1",
            str(out),
        ]
        if options.dry_run:
            return self.finish(
                operation="waveform",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("waveform", out),
            )
        ok, msg = self._ff(argv, False)
        if not ok:
            # Fallback: simple WAV peak plot via stdlib if showwavespic unavailable.
            ok2, msg2 = self._waveform_fallback(src, out, width, height)
            return self.finish(
                operation="waveform",
                paths=paths,
                output=out if ok2 else None,
                backup=backup if ok2 else None,
                options=options,
                success=ok2,
                message="Waveform generated (fallback)" if ok2 else msg2 or msg,
                error=None if ok2 else (msg2 or msg),
            )
        return self.finish(
            operation="waveform",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message="Waveform generated",
        )

    def _waveform_fallback(
        self, src: Path, out: Path, width: int, height: int
    ) -> tuple[bool, str]:
        try:
            Image = require_module("PIL.Image", extra="image", feature="Waveform fallback")
            ImageDraw = require_module("PIL.ImageDraw", extra="image", feature="Waveform fallback")
        except ImportError as exc:
            return False, str(exc)

        wav_tmp = src.with_suffix(".tmp_wave.wav")
        conv = run_command(
            ["ffmpeg", "-y", "-i", str(src), "-ac", "1", "-ar", "8000", str(wav_tmp)],
            timeout=120,
        )
        if not conv.ok:
            return False, conv.stderr
        try:
            with wave.open(str(wav_tmp), "rb") as wf:
                n = wf.getnframes()
                raw = wf.readframes(n)
                sample_width = wf.getsampwidth()
            if sample_width == 2:
                samples = struct.unpack("<" + "h" * (len(raw) // 2), raw)
            else:
                samples = [b - 128 for b in raw]
            step = max(len(samples) // width, 1)
            img = Image.new("RGB", (width, height), (20, 24, 32))
            draw = ImageDraw.Draw(img)
            mid = height // 2
            for x in range(width):
                chunk = samples[x * step : (x + 1) * step]
                if not chunk:
                    break
                peak = max(abs(min(chunk)), abs(max(chunk))) / 32768.0
                amp = int(peak * (height / 2 - 2))
                draw.line([(x, mid - amp), (x, mid + amp)], fill=(74, 144, 217))
            out.parent.mkdir(parents=True, exist_ok=True)
            img.save(out)
            return True, "ok"
        finally:
            if wav_tmp.exists():
                wav_tmp.unlink()

    def _transcribe(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        try:
            whisper = require_module("whisper", extra="audio-ai", feature="Transcription")
        except ImportError as exc:
            return self.finish(
                operation="transcribe",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error=str(exc),
            )
        model_name = str(kw.get("model", "tiny"))  # tiny fits 8GB machines
        out, backup = self.prepare_output(
            src, options, suffix=".txt", tag="transcript", operation="transcribe"
        )
        if options.dry_run:
            return self.finish(
                operation="transcribe",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("transcribe", out),
                details={"model": model_name},
            )
        model = whisper.load_model(model_name)
        result = model.transcribe(str(src))
        text = result.get("text", "").strip()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8")
        return self.finish(
            operation="transcribe",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message="Transcription complete",
            details={"model": model_name, "chars": len(text)},
        )
