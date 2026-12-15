"""Video editing via FFmpeg / FFprobe."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from paramedit.modules.base import EditModule
from paramedit.types import Capability, EditOptions, EditResult, FileInfo
from paramedit.utils.subprocess_safe import run_command, which_allowed

ASPECT_PRESETS = {
    "youtube": (1920, 1080),  # 16:9
    "instagram": (1080, 1080),  # 1:1
    "shorts": (1080, 1920),  # 9:16
    "tiktok": (1080, 1920),
    "reels": (1080, 1920),
}


class VideoModule(EditModule):
    name = "video"

    def capabilities(self) -> list[Capability]:
        status = "supported" if which_allowed("ffmpeg") else "unsupported"
        req = ["ffmpeg", "ffprobe"]
        return [
            Capability("trim", self.name, "Trim video by start/end timestamps", status=status, requires=req),
            Capability("split", self.name, "Split video at a timestamp", status=status, requires=req),
            Capability("merge", self.name, "Concatenate videos", status=status, requires=req),
            Capability("speed", self.name, "Change playback speed", status=status, requires=req),
            Capability("audio_extract", self.name, "Extract audio track", status=status, requires=req),
            Capability("music", self.name, "Add background music", status=status, requires=req),
            Capability("subtitle", self.name, "Burn-in / soft subtitles", status=status, requires=req),
            Capability("text", self.name, "Add text overlay", status=status, requires=req),
            Capability("aspect", self.name, "Convert aspect for YouTube/IG/Shorts", status=status, requires=req),
            Capability("compress", self.name, "Compress / convert video", status=status, requires=req),
            Capability("thumbnail", self.name, "Generate thumbnail image", status=status, requires=req),
            Capability(
                "transition",
                self.name,
                "Crossfade transition between two clips",
                status="experimental" if status == "supported" else status,
                requires=req,
            ),
            Capability(
                "effect",
                self.name,
                "Basic effects (fade, grayscale)",
                status=status,
                requires=req,
            ),
        ]

    def _ensure_ffmpeg(self) -> str | None:
        if not which_allowed("ffmpeg") or not which_allowed("ffprobe"):
            return "FFmpeg/FFprobe not found. Install: brew install ffmpeg"
        return None

    def inspect(self, path: Path) -> FileInfo:
        err = self._ensure_ffmpeg()
        details: dict[str, Any] = {}
        if err:
            details["error"] = err
        else:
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
                streams = data.get("streams", [])
                video = next((s for s in streams if s.get("codec_type") == "video"), {})
                details = {
                    "duration": float(fmt.get("duration") or 0),
                    "size": int(fmt.get("size") or path.stat().st_size),
                    "bit_rate": fmt.get("bit_rate"),
                    "width": video.get("width"),
                    "height": video.get("height"),
                    "codec": video.get("codec_name"),
                    "fps": video.get("r_frame_rate"),
                }
            else:
                details["error"] = result.stderr
        return FileInfo(
            path=str(path),
            exists=True,
            size_bytes=path.stat().st_size,
            mime_hint="video/" + path.suffix.lstrip(".").lower(),
            module=self.name,
            details=details,
        )

    def edit(self, operation: str, paths: list[Path], options: EditOptions, **kwargs: Any) -> EditResult:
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
        op = operation.lower().replace("-", "_")
        handlers = {
            "trim": self._trim,
            "split": self._split,
            "merge": self._merge,
            "speed": self._speed,
            "audio_extract": self._audio_extract,
            "extract_audio": self._audio_extract,
            "music": self._music,
            "subtitle": self._subtitle,
            "text": self._text,
            "aspect": self._aspect,
            "compress": self._compress,
            "convert": self._compress,
            "thumbnail": self._thumbnail,
            "transition": self._transition,
            "effect": self._effect,
        }
        if op not in handlers:
            return EditResult(
                success=False,
                operation=operation,
                module=self.name,
                input_paths=[str(p) for p in paths],
                output_path=None,
                error=f"Unknown video operation: {operation}",
            )
        return handlers[op](paths, options, **kwargs)

    def _run_ffmpeg(self, argv: list[str], *, dry_run: bool) -> tuple[bool, str]:
        if dry_run:
            return True, "dry-run"
        result = run_command(argv, timeout=1800)
        if not result.ok:
            return False, result.stderr.strip() or "ffmpeg failed"
        return True, "ok"

    def _trim(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        start = str(kw.get("start", "0"))
        end = kw.get("end")
        duration = kw.get("duration")
        out, backup = self.prepare_output(src, options, tag="trim", operation="trim")
        argv = ["ffmpeg", "-y", "-ss", str(start), "-i", str(src)]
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
                details={"argv": argv},
            )
        ok, msg = self._run_ffmpeg(argv, dry_run=False)
        return self.finish(
            operation="trim",
            paths=paths,
            output=out if ok else None,
            backup=backup if ok else None,
            options=options,
            success=ok,
            message="Trimmed video" if ok else msg,
            error=None if ok else msg,
            details={"start": start, "end": end, "duration": duration},
        )

    def _split(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        at = str(kw.get("at", kw.get("timestamp", "10")))
        out1 = options.output or src.with_name(f"{src.stem}_part1{src.suffix}")
        out2 = src.with_name(f"{src.stem}_part2{src.suffix}")
        if options.dry_run:
            return self.finish(
                operation="split",
                paths=paths,
                output=out1,
                backup=None,
                options=options,
                message=self.dry_message("split", out1),
                details={"part2": str(out2), "at": at},
            )
        ok1, msg1 = self._run_ffmpeg(
            ["ffmpeg", "-y", "-i", str(src), "-t", at, "-c", "copy", str(out1)],
            dry_run=False,
        )
        if not ok1:
            return self.finish(
                operation="split",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error=msg1,
            )
        ok2, msg2 = self._run_ffmpeg(
            ["ffmpeg", "-y", "-ss", at, "-i", str(src), "-c", "copy", str(out2)],
            dry_run=False,
        )
        return self.finish(
            operation="split",
            paths=paths,
            output=out1 if ok2 else None,
            backup=None,
            options=options,
            success=ok2,
            message=f"Split at {at}" if ok2 else msg2,
            error=None if ok2 else msg2,
            details={"part1": str(out1), "part2": str(out2), "at": at},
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
                error="merge requires at least two videos",
            )
        out = options.output or paths[0].with_name(f"{paths[0].stem}_merged{paths[0].suffix}")
        list_file = paths[0].parent / ".paramedit_concat.txt"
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
            ok, msg = self._run_ffmpeg(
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
                dry_run=False,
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
            message=f"Merged {len(paths)} videos" if ok else msg,
            error=None if ok else msg,
        )

    def _speed(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        factor = float(kw.get("speed", kw.get("factor", 1.5)))
        if factor <= 0:
            return self.finish(
                operation="speed",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error="speed must be > 0",
            )
        out, backup = self.prepare_output(src, options, tag="speed", operation="speed")
        # Clamp atempo chain to 0.5–2.0 range by chaining filters if needed.
        atempo_filters: list[str] = []
        remaining = factor
        # For video setpts and audio atempo.
        while remaining > 2.0:
            atempo_filters.append("atempo=2.0")
            remaining /= 2.0
        while remaining < 0.5:
            atempo_filters.append("atempo=0.5")
            remaining /= 0.5
        atempo_filters.append(f"atempo={remaining:.6f}")
        vf = f"setpts={1.0 / factor}*PTS"
        af = ",".join(atempo_filters)
        argv = [
            "ffmpeg",
            "-y",
            "-i",
            str(src),
            "-filter_complex",
            f"[0:v]{vf}[v];[0:a]{af}[a]",
            "-map",
            "[v]",
            "-map",
            "[a]",
            str(out),
        ]
        if options.dry_run:
            return self.finish(
                operation="speed",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("speed", out),
                details={"speed": factor},
            )
        ok, msg = self._run_ffmpeg(argv, dry_run=False)
        # Fallback if no audio stream.
        if not ok and ("Stream map" in msg or "matches no streams" in msg.lower()):
            ok, msg = self._run_ffmpeg(
                ["ffmpeg", "-y", "-i", str(src), "-filter:v", vf, "-an", str(out)],
                dry_run=False,
            )
        return self.finish(
            operation="speed",
            paths=paths,
            output=out if ok else None,
            backup=backup if ok else None,
            options=options,
            success=ok,
            message=f"Speed set to {factor}x" if ok else msg,
            error=None if ok else msg,
            details={"speed": factor},
        )

    def _audio_extract(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        fmt = str(kw.get("format", "mp3")).lower()
        out, backup = self.prepare_output(
            src, options, suffix=f".{fmt}", tag="audio", operation="audio_extract"
        )
        argv = ["ffmpeg", "-y", "-i", str(src), "-vn", "-acodec", "libmp3lame" if fmt == "mp3" else "copy", str(out)]
        if fmt == "wav":
            argv = ["ffmpeg", "-y", "-i", str(src), "-vn", str(out)]
        if options.dry_run:
            return self.finish(
                operation="audio_extract",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("audio_extract", out),
            )
        ok, msg = self._run_ffmpeg(argv, dry_run=False)
        return self.finish(
            operation="audio_extract",
            paths=paths,
            output=out if ok else None,
            backup=backup if ok else None,
            options=options,
            success=ok,
            message="Audio extracted" if ok else msg,
            error=None if ok else msg,
        )

    def _music(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        if len(paths) < 2:
            return self.finish(
                operation="music",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error="music requires video and audio paths",
            )
        video, audio = paths[0], paths[1]
        volume = float(kw.get("volume", 0.3))
        out, backup = self.prepare_output(video, options, tag="music", operation="music")
        argv = [
            "ffmpeg",
            "-y",
            "-i",
            str(video),
            "-i",
            str(audio),
            "-filter_complex",
            f"[1:a]volume={volume}[bg];[0:a][bg]amix=inputs=2:duration=first:dropout_transition=2[a]",
            "-map",
            "0:v",
            "-map",
            "[a]",
            "-c:v",
            "copy",
            "-shortest",
            str(out),
        ]
        if options.dry_run:
            return self.finish(
                operation="music",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("music", out),
            )
        ok, msg = self._run_ffmpeg(argv, dry_run=False)
        if not ok:
            # Video may lack audio — replace instead of mix.
            ok, msg = self._run_ffmpeg(
                [
                    "ffmpeg",
                    "-y",
                    "-i",
                    str(video),
                    "-i",
                    str(audio),
                    "-map",
                    "0:v",
                    "-map",
                    "1:a",
                    "-c:v",
                    "copy",
                    "-shortest",
                    str(out),
                ],
                dry_run=False,
            )
        return self.finish(
            operation="music",
            paths=paths,
            output=out if ok else None,
            backup=backup if ok else None,
            options=options,
            success=ok,
            message="Background music added" if ok else msg,
            error=None if ok else msg,
        )

    def _subtitle(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        srt = kw.get("subtitles") or kw.get("srt")
        if not srt and len(paths) > 1:
            srt = str(paths[1])
        if not srt:
            return self.finish(
                operation="subtitle",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error="Provide subtitles file via --subtitles",
            )
        srt_path = Path(str(srt))
        burn = bool(kw.get("burn", True))
        out, backup = self.prepare_output(src, options, tag="subs", operation="subtitle")
        if burn:
            # Escape path for subtitles filter.
            escaped = srt_path.resolve().as_posix().replace(":", "\\:").replace("'", "\\'")
            argv = ["ffmpeg", "-y", "-i", str(src), "-vf", f"subtitles='{escaped}'", str(out)]
        else:
            argv = [
                "ffmpeg",
                "-y",
                "-i",
                str(src),
                "-i",
                str(srt_path),
                "-c",
                "copy",
                "-c:s",
                "mov_text",
                str(out),
            ]
        if options.dry_run:
            return self.finish(
                operation="subtitle",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("subtitle", out),
            )
        ok, msg = self._run_ffmpeg(argv, dry_run=False)
        return self.finish(
            operation="subtitle",
            paths=paths,
            output=out if ok else None,
            backup=backup if ok else None,
            options=options,
            success=ok,
            message="Subtitles applied" if ok else msg,
            error=None if ok else msg,
        )

    def _text(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        text = str(kw.get("text", "ParamEdit")).replace(":", "\\:").replace("'", "\\'")
        out, backup = self.prepare_output(src, options, tag="text", operation="text")
        vf = f"drawtext=text='{text}':fontsize=36:fontcolor=white:x=20:y=20:box=1:boxcolor=black@0.4"
        argv = ["ffmpeg", "-y", "-i", str(src), "-vf", vf, "-c:a", "copy", str(out)]
        if options.dry_run:
            return self.finish(
                operation="text",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("text", out),
            )
        ok, msg = self._run_ffmpeg(argv, dry_run=False)
        return self.finish(
            operation="text",
            paths=paths,
            output=out if ok else None,
            backup=backup if ok else None,
            options=options,
            success=ok,
            message="Text overlay added" if ok else msg,
            error=None if ok else msg,
        )

    def _aspect(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        preset = str(kw.get("preset", kw.get("aspect", "youtube"))).lower()
        if preset not in ASPECT_PRESETS:
            return self.finish(
                operation="aspect",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error=f"Unknown preset. Choose from: {', '.join(ASPECT_PRESETS)}",
            )
        w, h = ASPECT_PRESETS[preset]
        out, backup = self.prepare_output(src, options, tag=preset, operation="aspect")
        vf = f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2"
        argv = ["ffmpeg", "-y", "-i", str(src), "-vf", vf, "-c:a", "copy", str(out)]
        if options.dry_run:
            return self.finish(
                operation="aspect",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("aspect", out),
                details={"preset": preset, "size": [w, h]},
            )
        ok, msg = self._run_ffmpeg(argv, dry_run=False)
        return self.finish(
            operation="aspect",
            paths=paths,
            output=out if ok else None,
            backup=backup if ok else None,
            options=options,
            success=ok,
            message=f"Aspect set to {preset} ({w}x{h})" if ok else msg,
            error=None if ok else msg,
            details={"preset": preset, "size": [w, h]},
        )

    def _compress(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        crf = int(kw.get("crf", 28))
        fmt = str(kw.get("format", src.suffix.lstrip(".") or "mp4")).lower()
        out, backup = self.prepare_output(
            src, options, suffix=f".{fmt}", tag="compressed", operation="compress"
        )
        argv = [
            "ffmpeg",
            "-y",
            "-i",
            str(src),
            "-vcodec",
            "libx264",
            "-crf",
            str(crf),
            "-preset",
            "medium",
            "-acodec",
            "aac",
            str(out),
        ]
        if options.dry_run:
            return self.finish(
                operation="compress",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("compress", out),
            )
        ok, msg = self._run_ffmpeg(argv, dry_run=False)
        return self.finish(
            operation="compress",
            paths=paths,
            output=out if ok else None,
            backup=backup if ok else None,
            options=options,
            success=ok,
            message=f"Compressed with CRF {crf}" if ok else msg,
            error=None if ok else msg,
            details={"crf": crf},
        )

    def _thumbnail(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        at = str(kw.get("at", "00:00:01"))
        out, backup = self.prepare_output(
            src, options, suffix=".jpg", tag="thumb", operation="thumbnail"
        )
        argv = ["ffmpeg", "-y", "-ss", at, "-i", str(src), "-frames:v", "1", str(out)]
        if options.dry_run:
            return self.finish(
                operation="thumbnail",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("thumbnail", out),
            )
        ok, msg = self._run_ffmpeg(argv, dry_run=False)
        return self.finish(
            operation="thumbnail",
            paths=paths,
            output=out if ok else None,
            backup=backup if ok else None,
            options=options,
            success=ok,
            message="Thumbnail generated" if ok else msg,
            error=None if ok else msg,
        )

    def _transition(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        if len(paths) < 2:
            return self.finish(
                operation="transition",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error="transition requires two clips",
            )
        a, b = paths[0], paths[1]
        duration = float(kw.get("duration", 1.0))
        out = options.output or a.with_name(f"{a.stem}_transition{a.suffix}")
        # xfade needs absolute timestamps; use a simple crossfade assuming known offset.
        offset = float(kw.get("offset", 2.0))
        argv = [
            "ffmpeg",
            "-y",
            "-i",
            str(a),
            "-i",
            str(b),
            "-filter_complex",
            f"xfade=transition=fade:duration={duration}:offset={offset}",
            "-c:a",
            "aac",
            str(out),
        ]
        if options.dry_run:
            return self.finish(
                operation="transition",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("transition", out),
            )
        ok, msg = self._run_ffmpeg(argv, dry_run=False)
        return self.finish(
            operation="transition",
            paths=paths,
            output=out if ok else None,
            backup=None,
            options=options,
            success=ok,
            message="Transition applied" if ok else msg,
            error=None if ok else msg,
            details={"duration": duration, "offset": offset},
        )

    def _effect(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        effect = str(kw.get("effect", "fade")).lower()
        out, backup = self.prepare_output(src, options, tag=effect, operation="effect")
        if effect == "grayscale":
            vf = "hue=s=0"
        elif effect == "fade":
            fade_d = float(kw.get("duration", 1.0))
            vf = f"fade=t=in:st=0:d={fade_d},fade=t=out:st=5:d={fade_d}"
        else:
            return self.finish(
                operation="effect",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error="Supported effects: fade, grayscale",
            )
        argv = ["ffmpeg", "-y", "-i", str(src), "-vf", vf, "-c:a", "copy", str(out)]
        if options.dry_run:
            return self.finish(
                operation="effect",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("effect", out),
            )
        ok, msg = self._run_ffmpeg(argv, dry_run=False)
        return self.finish(
            operation="effect",
            paths=paths,
            output=out if ok else None,
            backup=backup if ok else None,
            options=options,
            success=ok,
            message=f"Effect '{effect}' applied" if ok else msg,
            error=None if ok else msg,
        )
