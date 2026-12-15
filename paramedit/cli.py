"""paramedit — unified CLI for ParamEdit."""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import click

from paramedit import __tagline__, __version__
from paramedit.engine import EditEngine, result_to_json
from paramedit.types import EditOptions


def _engine(ctx: click.Context) -> EditEngine:
    return EditEngine(workspace=ctx.obj.get("workspace"))


def _options_from_ctx(ctx: click.Context, **overrides: Any) -> EditOptions:
    obj = ctx.obj or {}
    return EditOptions(
        dry_run=bool(overrides.get("dry_run", obj.get("dry_run", False))),
        overwrite=bool(overrides.get("overwrite", obj.get("overwrite", False))),
        output=Path(overrides["output"]) if overrides.get("output") else None,
        backup=bool(overrides.get("backup", obj.get("backup", True))),
        workspace=obj.get("workspace"),
        confirm_destructive=bool(
            overrides.get("confirm_destructive", obj.get("confirm_destructive", False))
        ),
        json_mode=bool(obj.get("json", False)),
    )


def _emit(ctx: click.Context, payload: Any, *, plain: str | None = None) -> None:
    if ctx.obj.get("json"):
        if hasattr(payload, "to_dict"):
            click.echo(result_to_json(payload))
        else:
            click.echo(json.dumps(payload, indent=2, default=str))
    else:
        click.echo(plain if plain is not None else result_to_json(payload))


def _parse_json_opt(value: str | None) -> Any:
    if value is None:
        return None
    return json.loads(value)


def _flag_callback(key: str) -> Callable:
    """Set ctx.obj[key] only when the flag/option is actively provided."""

    def _cb(ctx: click.Context, param: click.Parameter, value: Any) -> Any:
        ctx.ensure_object(dict)
        if param.is_flag:
            if value:
                ctx.obj[key] = True
        elif value is not None:
            ctx.obj[key] = value
        return value

    return _cb


def _no_backup_callback(ctx: click.Context, param: click.Parameter, value: bool) -> bool:
    ctx.ensure_object(dict)
    if value:
        ctx.obj["backup"] = False
    return value


def _workspace_callback(
    ctx: click.Context, param: click.Parameter, value: Path | None
) -> Path | None:
    ctx.ensure_object(dict)
    if value is not None:
        ctx.obj["workspace"] = value.resolve()
    return value


def _apply_global_flags(fn: Callable) -> Callable:
    """Allow global flags before or after the subcommand name."""
    opts = [
        click.option(
            "--json",
            "json_mode",
            is_flag=True,
            default=False,
            expose_value=False,
            callback=_flag_callback("json"),
            help="Machine-readable JSON output.",
        ),
        click.option(
            "--workspace",
            type=click.Path(path_type=Path),
            default=None,
            expose_value=False,
            callback=_workspace_callback,
            help="Workspace root.",
        ),
        click.option(
            "--dry-run",
            is_flag=True,
            default=False,
            expose_value=False,
            callback=_flag_callback("dry_run"),
            help="Preview without writing files.",
        ),
        click.option(
            "--overwrite",
            is_flag=True,
            default=False,
            expose_value=False,
            callback=_flag_callback("overwrite"),
            help="Allow overwriting originals (creates backups).",
        ),
        click.option(
            "--no-backup",
            is_flag=True,
            default=False,
            expose_value=False,
            callback=_no_backup_callback,
            help="Disable automatic backups.",
        ),
        click.option(
            "--confirm-destructive",
            is_flag=True,
            default=False,
            expose_value=False,
            callback=_flag_callback("confirm_destructive"),
            help="Acknowledge destructive operations.",
        ),
    ]
    for opt in reversed(opts):
        fn = opt(fn)
    return fn


@click.group()
@click.version_option(__version__, prog_name="paramedit")
@_apply_global_flags
@click.pass_context
def main(ctx: click.Context) -> None:
    """ParamEdit — One Skill. Unlimited Editing.

    Global flags work before or after the subcommand, e.g.:
    ``paramedit --json doctor`` or ``paramedit doctor --json``.
    """
    ctx.ensure_object(dict)
    ctx.obj.setdefault("json", False)
    ctx.obj.setdefault("workspace", None)
    ctx.obj.setdefault("dry_run", False)
    ctx.obj.setdefault("overwrite", False)
    ctx.obj.setdefault("backup", True)
    ctx.obj.setdefault("confirm_destructive", False)


@main.command()
@_apply_global_flags
@click.pass_context
def doctor(ctx: click.Context) -> None:
    """Check environment and dependencies."""
    report = _engine(ctx).doctor()
    if ctx.obj.get("json"):
        click.echo(json.dumps(report, indent=2))
        return
    click.echo(f"ParamEdit {report['version']} — {__tagline__}")
    click.echo(f"Developer: {report['developer']}")
    deps = report["dependencies"]
    click.echo(f"Core OK: {deps['ok']}")
    for item in deps["items"]:
        mark = "✓" if item["available"] else "✗"
        opt = "optional" if item["optional"] else "required"
        click.echo(f"  {mark} {item['name']} ({opt}) — {', '.join(item['used_by'])}")
        if not item["available"] and item["install_hint"]:
            click.echo(f"      → {item['install_hint']}")


@main.command("capabilities")
@_apply_global_flags
@click.pass_context
def capabilities_cmd(ctx: click.Context) -> None:
    """List editing capabilities and status."""
    caps = _engine(ctx).list_capabilities()
    if ctx.obj.get("json"):
        click.echo(json.dumps(caps, indent=2))
        return
    current = None
    for cap in caps:
        if cap["module"] != current:
            current = cap["module"]
            click.echo(f"\n[{current}]")
        click.echo(f"  - {cap['name']} ({cap['status']}): {cap['description']}")


@main.command()
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--module", default=None, help="Force module detection.")
@_apply_global_flags
@click.pass_context
def inspect(ctx: click.Context, path: Path, module: str | None) -> None:
    """Inspect a file and return structured metadata."""
    info = _engine(ctx).inspect(path, module=module)
    _emit(ctx, info, plain=result_to_json(info))


@main.command()
@_apply_global_flags
@click.pass_context
def undo(ctx: click.Context) -> None:
    """Undo the last recorded edit."""
    result = _engine(ctx).undo()
    _emit(ctx, result, plain=result.get("message") or result.get("error"))


@main.command("verify")
@click.argument("path", type=click.Path(path_type=Path))
@_apply_global_flags
@click.pass_context
def verify(ctx: click.Context, path: Path) -> None:
    """Verify an output file exists and is readable."""
    result = _engine(ctx).verify_output(path)
    _emit(ctx, result, plain=f"OK {result['path']} ({result['size_bytes']} bytes)")


def _common_edit_options(fn: Callable) -> Callable:
    fn = click.option("--output", "-o", type=click.Path(path_type=Path), default=None)(fn)
    fn = _apply_global_flags(fn)
    return fn


def _run_module_op(
    ctx: click.Context,
    module: str,
    operation: str,
    paths: list[Path],
    output: Path | None = None,
    **kwargs: Any,
) -> None:
    opts = _options_from_ctx(ctx, output=output)
    result = _engine(ctx).edit(module, operation, paths, options=opts, **kwargs)
    if ctx.obj.get("json"):
        click.echo(result_to_json(result))
    else:
        if result.success:
            click.echo(result.message or "OK")
            if result.output_path:
                click.echo(f"Output: {result.output_path}")
            if result.backup_path:
                click.echo(f"Backup: {result.backup_path}")
        else:
            click.echo(f"Error: {result.error or result.message}", err=True)
            sys.exit(1)


# ---- Image ----
@main.group()
def image() -> None:
    """Image editing commands."""


@image.command("resize")
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--width", type=int, default=None)
@click.option("--height", type=int, default=None)
@_common_edit_options
@click.pass_context
def image_resize(ctx: click.Context, path: Path, width: int | None, height: int | None, output: Path | None) -> None:
    _run_module_op(ctx, "image", "resize", [path], output=output, width=width, height=height)


@image.command("crop")
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--left", type=int, required=True)
@click.option("--top", type=int, required=True)
@click.option("--right", type=int, required=True)
@click.option("--bottom", type=int, required=True)
@_common_edit_options
@click.pass_context
def image_crop(ctx: click.Context, path: Path, left: int, top: int, right: int, bottom: int, output: Path | None) -> None:
    _run_module_op(ctx, "image", "crop", [path], output=output, left=left, top=top, right=right, bottom=bottom)


@image.command("rotate")
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--degrees", type=float, default=90)
@_common_edit_options
@click.pass_context
def image_rotate(ctx: click.Context, path: Path, degrees: float, output: Path | None) -> None:
    _run_module_op(ctx, "image", "rotate", [path], output=output, degrees=degrees)


@image.command("compress")
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--quality", type=int, default=75)
@_common_edit_options
@click.pass_context
def image_compress(ctx: click.Context, path: Path, quality: int, output: Path | None) -> None:
    _run_module_op(ctx, "image", "compress", [path], output=output, quality=quality)


@image.command("adjust")
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--brightness", type=float, default=1.0)
@click.option("--contrast", type=float, default=1.0)
@click.option("--saturation", type=float, default=1.0)
@click.option("--sharpness", type=float, default=1.0)
@_common_edit_options
@click.pass_context
def image_adjust(ctx: click.Context, path: Path, brightness: float, contrast: float, saturation: float, sharpness: float, output: Path | None) -> None:
    _run_module_op(
        ctx,
        "image",
        "adjust",
        [path],
        output=output,
        brightness=brightness,
        contrast=contrast,
        saturation=saturation,
        sharpness=sharpness,
    )


@image.command("convert")
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--format", "fmt", required=True)
@_common_edit_options
@click.pass_context
def image_convert(ctx: click.Context, path: Path, fmt: str, output: Path | None) -> None:
    _run_module_op(ctx, "image", "convert", [path], output=output, format=fmt)


@image.command("watermark")
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--text", default="ParamEdit")
@_common_edit_options
@click.pass_context
def image_watermark(ctx: click.Context, path: Path, text: str, output: Path | None) -> None:
    _run_module_op(ctx, "image", "watermark", [path], output=output, text=text)


@image.command("filter")
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--name", "filter_name", default="grayscale")
@_common_edit_options
@click.pass_context
def image_filter(ctx: click.Context, path: Path, filter_name: str, output: Path | None) -> None:
    _run_module_op(ctx, "image", "filter", [path], output=output, filter=filter_name)


@image.command("combine")
@click.argument("paths", nargs=-1, required=True, type=click.Path(path_type=Path))
@click.option("--direction", type=click.Choice(["horizontal", "vertical"]), default="horizontal")
@_common_edit_options
@click.pass_context
def image_combine(ctx: click.Context, paths: tuple[Path, ...], direction: str, output: Path | None) -> None:
    _run_module_op(ctx, "image", "combine", list(paths), output=output, direction=direction)


@image.command("remove-bg")
@click.argument("path", type=click.Path(path_type=Path))
@_common_edit_options
@click.pass_context
def image_remove_bg(ctx: click.Context, path: Path, output: Path | None) -> None:
    _run_module_op(ctx, "image", "remove_bg", [path], output=output)


# ---- Video ----
@main.group()
def video() -> None:
    """Video editing commands."""


@video.command("trim")
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--start", default="0")
@click.option("--end", default=None)
@click.option("--duration", default=None)
@_common_edit_options
@click.pass_context
def video_trim(ctx: click.Context, path: Path, start: str, end: str | None, duration: str | None, output: Path | None) -> None:
    _run_module_op(ctx, "video", "trim", [path], output=output, start=start, end=end, duration=duration)


@video.command("merge")
@click.argument("paths", nargs=-1, required=True, type=click.Path(path_type=Path))
@_common_edit_options
@click.pass_context
def video_merge(ctx: click.Context, paths: tuple[Path, ...], output: Path | None) -> None:
    _run_module_op(ctx, "video", "merge", list(paths), output=output)


@video.command("speed")
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--factor", "speed", type=float, default=1.5)
@_common_edit_options
@click.pass_context
def video_speed(ctx: click.Context, path: Path, speed: float, output: Path | None) -> None:
    _run_module_op(ctx, "video", "speed", [path], output=output, speed=speed)


@video.command("aspect")
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--preset", type=click.Choice(["youtube", "instagram", "shorts", "tiktok", "reels"]), default="youtube")
@_common_edit_options
@click.pass_context
def video_aspect(ctx: click.Context, path: Path, preset: str, output: Path | None) -> None:
    _run_module_op(ctx, "video", "aspect", [path], output=output, preset=preset)


@video.command("compress")
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--crf", type=int, default=28)
@_common_edit_options
@click.pass_context
def video_compress(ctx: click.Context, path: Path, crf: int, output: Path | None) -> None:
    _run_module_op(ctx, "video", "compress", [path], output=output, crf=crf)


@video.command("thumbnail")
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--at", default="00:00:01")
@_common_edit_options
@click.pass_context
def video_thumbnail(ctx: click.Context, path: Path, at: str, output: Path | None) -> None:
    _run_module_op(ctx, "video", "thumbnail", [path], output=output, at=at)


@video.command("extract-audio")
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--format", "fmt", default="mp3")
@_common_edit_options
@click.pass_context
def video_extract_audio(ctx: click.Context, path: Path, fmt: str, output: Path | None) -> None:
    _run_module_op(ctx, "video", "audio_extract", [path], output=output, format=fmt)


# ---- Audio ----
@main.group()
def audio() -> None:
    """Audio editing commands."""


@audio.command("trim")
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--start", default="0")
@click.option("--end", default=None)
@_common_edit_options
@click.pass_context
def audio_trim(ctx: click.Context, path: Path, start: str, end: str | None, output: Path | None) -> None:
    _run_module_op(ctx, "audio", "trim", [path], output=output, start=start, end=end)


@audio.command("denoise")
@click.argument("path", type=click.Path(path_type=Path))
@_common_edit_options
@click.pass_context
def audio_denoise(ctx: click.Context, path: Path, output: Path | None) -> None:
    _run_module_op(ctx, "audio", "denoise", [path], output=output)


@audio.command("normalize")
@click.argument("path", type=click.Path(path_type=Path))
@_common_edit_options
@click.pass_context
def audio_normalize(ctx: click.Context, path: Path, output: Path | None) -> None:
    _run_module_op(ctx, "audio", "normalize", [path], output=output)


@audio.command("fade")
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--in", "fade_in", type=float, default=1.0)
@click.option("--out", "fade_out", type=float, default=1.0)
@_common_edit_options
@click.pass_context
def audio_fade(ctx: click.Context, path: Path, fade_in: float, fade_out: float, output: Path | None) -> None:
    _run_module_op(ctx, "audio", "fade", [path], output=output, fade_in=fade_in, fade_out=fade_out)


@audio.command("convert")
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--format", "fmt", required=True)
@_common_edit_options
@click.pass_context
def audio_convert(ctx: click.Context, path: Path, fmt: str, output: Path | None) -> None:
    _run_module_op(ctx, "audio", "convert", [path], output=output, format=fmt)


@audio.command("waveform")
@click.argument("path", type=click.Path(path_type=Path))
@_common_edit_options
@click.pass_context
def audio_waveform(ctx: click.Context, path: Path, output: Path | None) -> None:
    _run_module_op(ctx, "audio", "waveform", [path], output=output)


@audio.command("merge")
@click.argument("paths", nargs=-1, required=True, type=click.Path(path_type=Path))
@_common_edit_options
@click.pass_context
def audio_merge(ctx: click.Context, paths: tuple[Path, ...], output: Path | None) -> None:
    _run_module_op(ctx, "audio", "merge", list(paths), output=output)


# ---- PDF ----
@main.group()
def pdf() -> None:
    """PDF editing commands."""


@pdf.command("merge")
@click.argument("paths", nargs=-1, required=True, type=click.Path(path_type=Path))
@_common_edit_options
@click.pass_context
def pdf_merge(ctx: click.Context, paths: tuple[Path, ...], output: Path | None) -> None:
    _run_module_op(ctx, "pdf", "merge", list(paths), output=output)


@pdf.command("split")
@click.argument("path", type=click.Path(path_type=Path))
@_common_edit_options
@click.pass_context
def pdf_split(ctx: click.Context, path: Path, output: Path | None) -> None:
    _run_module_op(ctx, "pdf", "split", [path], output=output)


@pdf.command("extract-pages")
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--pages", required=True, help="e.g. 1-3,5")
@_common_edit_options
@click.pass_context
def pdf_extract_pages(ctx: click.Context, path: Path, pages: str, output: Path | None) -> None:
    _run_module_op(ctx, "pdf", "extract_pages", [path], output=output, pages=pages)


@pdf.command("rotate")
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--degrees", type=int, default=90)
@_common_edit_options
@click.pass_context
def pdf_rotate(ctx: click.Context, path: Path, degrees: int, output: Path | None) -> None:
    _run_module_op(ctx, "pdf", "rotate", [path], output=output, degrees=degrees)


@pdf.command("watermark")
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--text", default="ParamEdit")
@_common_edit_options
@click.pass_context
def pdf_watermark(ctx: click.Context, path: Path, text: str, output: Path | None) -> None:
    _run_module_op(ctx, "pdf", "watermark", [path], output=output, text=text)


@pdf.command("extract-text")
@click.argument("path", type=click.Path(path_type=Path))
@_common_edit_options
@click.pass_context
def pdf_extract_text(ctx: click.Context, path: Path, output: Path | None) -> None:
    _run_module_op(ctx, "pdf", "extract_text", [path], output=output)


@pdf.command("compress")
@click.argument("path", type=click.Path(path_type=Path))
@_common_edit_options
@click.pass_context
def pdf_compress(ctx: click.Context, path: Path, output: Path | None) -> None:
    _run_module_op(ctx, "pdf", "compress", [path], output=output)


# ---- Document ----
@main.group()
def document() -> None:
    """Word document commands."""


@document.command("create")
@click.option("--title", default="ParamEdit Document")
@click.option("--text", default="")
@_common_edit_options
@click.pass_context
def document_create(ctx: click.Context, title: str, text: str, output: Path | None) -> None:
    _run_module_op(ctx, "document", "create", [], output=output or Path("document.docx"), title=title, text=text)


@document.command("replace")
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--find", required=True)
@click.option("--replace", "replacement", required=True)
@_common_edit_options
@click.pass_context
def document_replace(ctx: click.Context, path: Path, find: str, replacement: str, output: Path | None) -> None:
    _run_module_op(ctx, "document", "replace", [path], output=output, find=find, replace=replacement)


# ---- Spreadsheet ----
@main.group()
def spreadsheet() -> None:
    """Spreadsheet commands."""


@spreadsheet.command("create")
@_common_edit_options
@click.pass_context
def spreadsheet_create(ctx: click.Context, output: Path | None) -> None:
    _run_module_op(ctx, "spreadsheet", "create", [], output=output or Path("workbook.xlsx"))


@spreadsheet.command("import-csv")
@click.argument("path", type=click.Path(path_type=Path))
@_common_edit_options
@click.pass_context
def spreadsheet_import_csv(ctx: click.Context, path: Path, output: Path | None) -> None:
    _run_module_op(ctx, "spreadsheet", "import_csv", [path], output=output)


@spreadsheet.command("export-csv")
@click.argument("path", type=click.Path(path_type=Path))
@_common_edit_options
@click.pass_context
def spreadsheet_export_csv(ctx: click.Context, path: Path, output: Path | None) -> None:
    _run_module_op(ctx, "spreadsheet", "export_csv", [path], output=output)


@spreadsheet.command("clean")
@click.argument("path", type=click.Path(path_type=Path))
@_common_edit_options
@click.pass_context
def spreadsheet_clean(ctx: click.Context, path: Path, output: Path | None) -> None:
    _run_module_op(ctx, "spreadsheet", "clean", [path], output=output)


# ---- Presentation ----
@main.group()
def presentation() -> None:
    """PowerPoint commands."""


@presentation.command("create")
@click.option("--title", default="ParamEdit Presentation")
@click.option("--subtitle", default="Param Web Solutions")
@_common_edit_options
@click.pass_context
def presentation_create(ctx: click.Context, title: str, subtitle: str, output: Path | None) -> None:
    _run_module_op(
        ctx,
        "presentation",
        "create",
        [],
        output=output or Path("presentation.pptx"),
        title=title,
        subtitle=subtitle,
    )


@presentation.command("add-slide")
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--title", default="New Slide")
@click.option("--body", default="")
@_common_edit_options
@click.pass_context
def presentation_add_slide(ctx: click.Context, path: Path, title: str, body: str, output: Path | None) -> None:
    _run_module_op(ctx, "presentation", "add_slide", [path], output=output, title=title, body=body)


# ---- Code ----
@main.group()
def code() -> None:
    """Code editing commands."""


@code.command("patch")
@click.argument("path", type=click.Path(path_type=Path))
@click.option("--old", required=True)
@click.option("--new", required=True)
@click.option("--replace-all", is_flag=True)
@_common_edit_options
@click.pass_context
def code_patch(ctx: click.Context, path: Path, old: str, new: str, replace_all: bool, output: Path | None) -> None:
    _run_module_op(ctx, "code", "patch", [path], output=output, old=old, new=new, replace_all=replace_all)


@code.command("search-replace")
@click.argument("root", type=click.Path(path_type=Path))
@click.option("--find", required=True)
@click.option("--replace", "replacement", required=True)
@click.option("--glob", default="*.*")
@_apply_global_flags
@click.pass_context
def code_search_replace(ctx: click.Context, root: Path, find: str, replacement: str, glob: str) -> None:
    _run_module_op(ctx, "code", "search_replace", [root], find=find, replace=replacement, glob=glob)


@code.command("syntax-check")
@click.argument("path", type=click.Path(path_type=Path))
@_apply_global_flags
@click.pass_context
def code_syntax_check(ctx: click.Context, path: Path) -> None:
    _run_module_op(ctx, "code", "syntax_check", [path])


@code.command("diff")
@click.argument("a", type=click.Path(path_type=Path))
@click.argument("b", type=click.Path(path_type=Path), required=False)
@_apply_global_flags
@click.pass_context
def code_diff(ctx: click.Context, a: Path, b: Path | None) -> None:
    paths = [a] if b is None else [a, b]
    _run_module_op(ctx, "code", "diff", paths)


@code.command("format")
@click.argument("path", type=click.Path(path_type=Path))
@_common_edit_options
@click.pass_context
def code_format(ctx: click.Context, path: Path, output: Path | None) -> None:
    _run_module_op(ctx, "code", "format", [path], output=output)


@main.group("pep")
def pep_group() -> None:
    """ParamEdit Protocol (PEP) — validate and run AI-generated JSON instructions."""


@pep_group.command("validate")
@click.argument("path", type=click.Path(path_type=Path), required=False)
@click.option("--text", default=None, help="Raw JSON or AI response text.")
@click.option("--selected", type=click.Path(path_type=Path), default=None)
@_apply_global_flags
@click.pass_context
def pep_validate(
    ctx: click.Context,
    path: Path | None,
    text: str | None,
    selected: Path | None,
) -> None:
    """Validate a PEP JSON document (never executes)."""
    from protocol.validator import extract_json_payload, validate_protocol

    if text:
        try:
            doc = extract_json_payload(text)
        except Exception as exc:
            payload = {"ok": False, "errors": [str(exc)]}
            _emit(ctx, payload, plain=json.dumps(payload, indent=2))
            sys.exit(1)
    elif path:
        doc = path
    else:
        click.echo("Provide PATH or --text", err=True)
        sys.exit(2)
    result = validate_protocol(doc, selected_file=str(selected) if selected else None)
    _emit(ctx, result.to_dict(), plain=json.dumps(result.to_dict(), indent=2))
    if not result.ok:
        sys.exit(1)


@pep_group.command("run")
@click.argument("path", type=click.Path(path_type=Path), required=False)
@click.option("--text", default=None, help="Raw JSON or AI response text.")
@click.option("--selected", type=click.Path(path_type=Path), default=None)
@click.option("--allow-destructive", is_flag=True, default=False)
@_apply_global_flags
@click.pass_context
def pep_run(
    ctx: click.Context,
    path: Path | None,
    text: str | None,
    selected: Path | None,
    allow_destructive: bool,
) -> None:
    """Validate and execute a PEP document via the editing engine."""
    from protocol.executor import execute_protocol
    from protocol.validator import extract_json_payload

    if text:
        doc: Any = extract_json_payload(text)
    elif path:
        doc = json.loads(path.read_text(encoding="utf-8"))
    else:
        click.echo("Provide PATH or --text", err=True)
        sys.exit(2)

    out = execute_protocol(
        doc,
        selected_file=selected,
        workspace=ctx.obj.get("workspace"),
        dry_run=bool(ctx.obj.get("dry_run")),
        allow_destructive=allow_destructive or bool(ctx.obj.get("confirm_destructive")),
        engine=_engine(ctx),
    )
    _emit(ctx, out, plain=json.dumps(out, indent=2, default=str))
    if not out.get("success"):
        sys.exit(1)


@pep_group.command("capabilities")
@_apply_global_flags
@click.pass_context
def pep_capabilities(ctx: click.Context) -> None:
    """List PEP-discoverable modules and actions."""
    from protocol.validator import discover_capabilities

    caps = discover_capabilities()
    _emit(ctx, caps, plain=json.dumps(caps, indent=2))


@main.command("web")
@click.option("--host", default="127.0.0.1", show_default=True)
@click.option("--port", default=8787, show_default=True, type=int)
@click.option("--reload", is_flag=True, default=False)
def web_cmd(host: str, port: int, reload: bool) -> None:
    """Start the local ParamEdit web application (FastAPI)."""
    try:
        import uvicorn
    except ImportError as exc:
        raise SystemExit(
            "Web UI requires the web extra. Install with: pip install 'paramedit[web]'"
        ) from exc

    uvicorn.run(
        "web.backend.app:app",
        host=host,
        port=port,
        reload=reload,
    )


@main.command("mcp")
def mcp_cmd() -> None:
    """Run the optional MCP server over stdio."""
    from paramedit.mcp_server import run_stdio

    run_stdio()


if __name__ == "__main__":
    main()
