"""Optional MCP server for ParamEdit (stdio transport)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from paramedit.engine import EditEngine
from paramedit.types import EditOptions


def _engine(workspace: str | None = None) -> EditEngine:
    return EditEngine(workspace=Path(workspace).resolve() if workspace else None)


def _opts(arguments: dict[str, Any]) -> EditOptions:
    output = arguments.get("output")
    return EditOptions(
        dry_run=bool(arguments.get("dry_run", False)),
        overwrite=bool(arguments.get("overwrite", False)),
        output=Path(output) if output else None,
        backup=bool(arguments.get("backup", True)),
        workspace=Path(arguments["workspace"]).resolve() if arguments.get("workspace") else None,
        confirm_destructive=bool(arguments.get("confirm_destructive", False)),
    )


def _error(message: str) -> dict[str, Any]:
    return {"success": False, "error": message}


def _load_mcp_server_class():
    """Support MCP Python SDK v2 (MCPServer) and v1 (FastMCP)."""
    try:
        from mcp.server import MCPServer

        return MCPServer
    except ImportError:
        pass
    try:
        from mcp.server.mcpserver import MCPServer

        return MCPServer
    except ImportError:
        pass
    try:
        from mcp.server.fastmcp import FastMCP

        return FastMCP
    except ImportError as exc:
        raise ImportError(
            "MCP support requires the 'mcp' package. Install with: pip install 'paramedit[mcp]'"
        ) from exc


def build_server():
    """Create an MCP server instance using the official Python SDK."""
    Server = _load_mcp_server_class()
    mcp = Server(
        "paramedit",
        instructions=(
            "ParamEdit by Param Web Solutions — One Skill. Unlimited Editing. "
            "Edit local files safely. Never overwrite originals without overwrite=true. "
            "Never execute arbitrary shell commands. Never upload private files."
        ),
    )

    @mcp.tool()
    def list_capabilities() -> dict[str, Any]:
        """List all ParamEdit editing capabilities and dependency status."""
        return {"capabilities": _engine().list_capabilities(), "doctor": _engine().doctor()}

    @mcp.tool()
    def inspect_file(path: str, module: str | None = None, workspace: str | None = None) -> dict[str, Any]:
        """Inspect a local file and return structured metadata."""
        try:
            info = _engine(workspace).inspect(path, module=module)
            return info.to_dict()
        except Exception as exc:
            return _error(str(exc))

    @mcp.tool()
    def edit_image(
        path: str,
        operation: str,
        width: int | None = None,
        height: int | None = None,
        degrees: float | None = None,
        text: str | None = None,
        format: str | None = None,
        filter: str | None = None,
        brightness: float | None = None,
        contrast: float | None = None,
        saturation: float | None = None,
        sharpness: float | None = None,
        quality: int | None = None,
        left: int | None = None,
        top: int | None = None,
        right: int | None = None,
        bottom: int | None = None,
        paths: list[str] | None = None,
        output: str | None = None,
        dry_run: bool = False,
        overwrite: bool = False,
        workspace: str | None = None,
    ) -> dict[str, Any]:
        """Edit an image (resize, crop, rotate, compress, adjust, convert, watermark, filter, combine, remove_bg)."""
        args = {k: v for k, v in locals().items() if k not in {"path", "operation", "paths"} and v is not None}
        file_paths = paths or [path]
        opts = _opts({**args, "output": output, "dry_run": dry_run, "overwrite": overwrite, "workspace": workspace})
        result = _engine(workspace).edit("image", operation, file_paths, options=opts, **{
            k: v for k, v in args.items() if k not in {"output", "dry_run", "overwrite", "workspace", "backup", "confirm_destructive"}
        })
        return result.to_dict()

    @mcp.tool()
    def edit_video(
        path: str,
        operation: str,
        start: str | None = None,
        end: str | None = None,
        duration: str | None = None,
        speed: float | None = None,
        preset: str | None = None,
        crf: int | None = None,
        text: str | None = None,
        at: str | None = None,
        paths: list[str] | None = None,
        output: str | None = None,
        dry_run: bool = False,
        overwrite: bool = False,
        workspace: str | None = None,
    ) -> dict[str, Any]:
        """Edit video with FFmpeg (trim, merge, speed, aspect, compress, thumbnail, extract_audio, text, subtitle)."""
        kwargs = {
            k: v
            for k, v in {
                "start": start,
                "end": end,
                "duration": duration,
                "speed": speed,
                "preset": preset,
                "crf": crf,
                "text": text,
                "at": at,
            }.items()
            if v is not None
        }
        opts = _opts(
            {"output": output, "dry_run": dry_run, "overwrite": overwrite, "workspace": workspace}
        )
        result = _engine(workspace).edit("video", operation, paths or [path], options=opts, **kwargs)
        return result.to_dict()

    @mcp.tool()
    def edit_audio(
        path: str,
        operation: str,
        start: str | None = None,
        end: str | None = None,
        format: str | None = None,
        speed: float | None = None,
        semitones: float | None = None,
        fade_in: float | None = None,
        fade_out: float | None = None,
        paths: list[str] | None = None,
        output: str | None = None,
        dry_run: bool = False,
        overwrite: bool = False,
        workspace: str | None = None,
    ) -> dict[str, Any]:
        """Edit audio (trim, merge, denoise, normalize, fade, speed, pitch, convert, waveform, transcribe)."""
        kwargs = {
            k: v
            for k, v in {
                "start": start,
                "end": end,
                "format": format,
                "speed": speed,
                "semitones": semitones,
                "fade_in": fade_in,
                "fade_out": fade_out,
            }.items()
            if v is not None
        }
        opts = _opts(
            {"output": output, "dry_run": dry_run, "overwrite": overwrite, "workspace": workspace}
        )
        result = _engine(workspace).edit("audio", operation, paths or [path], options=opts, **kwargs)
        return result.to_dict()

    @mcp.tool()
    def edit_document(
        path: str | None = None,
        operation: str = "create",
        title: str | None = None,
        text: str | None = None,
        find: str | None = None,
        replace: str | None = None,
        output: str | None = None,
        dry_run: bool = False,
        overwrite: bool = False,
        workspace: str | None = None,
    ) -> dict[str, Any]:
        """Create or edit Word documents."""
        kwargs = {
            k: v
            for k, v in {"title": title, "text": text, "find": find, "replace": replace}.items()
            if v is not None
        }
        opts = _opts(
            {"output": output, "dry_run": dry_run, "overwrite": overwrite, "workspace": workspace}
        )
        paths = [path] if path else []
        result = _engine(workspace).edit("document", operation, paths, options=opts, **kwargs)
        return result.to_dict()

    @mcp.tool()
    def edit_pdf(
        path: str,
        operation: str,
        pages: str | None = None,
        degrees: int | None = None,
        text: str | None = None,
        fields_json: str | None = None,
        paths: list[str] | None = None,
        output: str | None = None,
        dry_run: bool = False,
        overwrite: bool = False,
        workspace: str | None = None,
    ) -> dict[str, Any]:
        """Edit PDFs (merge, split, extract_pages, rotate, watermark, extract_text, compress, fill_form)."""
        kwargs: dict[str, Any] = {}
        if pages is not None:
            kwargs["pages"] = pages
        if degrees is not None:
            kwargs["degrees"] = degrees
        if text is not None:
            kwargs["text"] = text
        if fields_json is not None:
            kwargs["fields"] = json.loads(fields_json)
        opts = _opts(
            {"output": output, "dry_run": dry_run, "overwrite": overwrite, "workspace": workspace}
        )
        result = _engine(workspace).edit("pdf", operation, paths or [path], options=opts, **kwargs)
        return result.to_dict()

    @mcp.tool()
    def edit_spreadsheet(
        path: str | None = None,
        operation: str = "create",
        cells_json: str | None = None,
        formula: str | None = None,
        cell: str | None = None,
        output: str | None = None,
        dry_run: bool = False,
        overwrite: bool = False,
        workspace: str | None = None,
    ) -> dict[str, Any]:
        """Create or edit spreadsheets / CSV files."""
        kwargs: dict[str, Any] = {}
        if cells_json:
            kwargs["cells"] = json.loads(cells_json)
        if formula is not None:
            kwargs["formula"] = formula
        if cell is not None:
            kwargs["cell"] = cell
        opts = _opts(
            {"output": output, "dry_run": dry_run, "overwrite": overwrite, "workspace": workspace}
        )
        paths = [path] if path else []
        result = _engine(workspace).edit("spreadsheet", operation, paths, options=opts, **kwargs)
        return result.to_dict()

    @mcp.tool()
    def edit_presentation(
        path: str | None = None,
        operation: str = "create",
        title: str | None = None,
        subtitle: str | None = None,
        body: str | None = None,
        index: int | None = None,
        output: str | None = None,
        dry_run: bool = False,
        overwrite: bool = False,
        workspace: str | None = None,
    ) -> dict[str, Any]:
        """Create or edit PowerPoint presentations."""
        kwargs = {
            k: v
            for k, v in {
                "title": title,
                "subtitle": subtitle,
                "body": body,
                "index": index,
            }.items()
            if v is not None
        }
        opts = _opts(
            {"output": output, "dry_run": dry_run, "overwrite": overwrite, "workspace": workspace}
        )
        paths = [path] if path else []
        result = _engine(workspace).edit("presentation", operation, paths, options=opts, **kwargs)
        return result.to_dict()

    @mcp.tool()
    def edit_code(
        path: str,
        operation: str,
        old: str | None = None,
        new: str | None = None,
        content: str | None = None,
        find: str | None = None,
        replace: str | None = None,
        replace_all: bool = False,
        glob: str | None = None,
        output: str | None = None,
        dry_run: bool = False,
        overwrite: bool = False,
        workspace: str | None = None,
    ) -> dict[str, Any]:
        """Edit source code (patch, write, search_replace, syntax_check, diff, format, backup)."""
        kwargs = {
            k: v
            for k, v in {
                "old": old,
                "new": new,
                "content": content,
                "find": find,
                "replace": replace,
                "replace_all": replace_all,
                "glob": glob,
            }.items()
            if v is not None
        }
        opts = _opts(
            {"output": output, "dry_run": dry_run, "overwrite": overwrite, "workspace": workspace}
        )
        result = _engine(workspace).edit("code", operation, [path], options=opts, **kwargs)
        return result.to_dict()

    @mcp.tool()
    def preview_changes(
        module: str,
        operation: str,
        path: str,
        kwargs_json: str = "{}",
        workspace: str | None = None,
    ) -> dict[str, Any]:
        """Dry-run an edit and return the planned result without writing files."""
        kwargs = json.loads(kwargs_json or "{}")
        result = _engine(workspace).preview(module, operation, [path], **kwargs)
        return result.to_dict()

    @mcp.tool()
    def undo_edit(workspace: str | None = None) -> dict[str, Any]:
        """Undo the last ParamEdit operation recorded in the workspace."""
        return _engine(workspace).undo()

    @mcp.tool()
    def verify_output(path: str, workspace: str | None = None) -> dict[str, Any]:
        """Verify that an output file exists and return inspection metadata."""
        try:
            return _engine(workspace).verify_output(path)
        except Exception as exc:
            return _error(str(exc))

    return mcp


def run_stdio() -> None:
    """Entry point for ``paramedit mcp`` / MCP client stdio transport."""
    server = build_server()
    # SDK v2 defaults to stdio when transport is omitted; v1 accepts transport=.
    try:
        server.run(transport="stdio")
    except TypeError:
        server.run()


if __name__ == "__main__":
    run_stdio()
