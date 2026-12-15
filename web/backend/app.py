"""ParamEdit local web API — FastAPI.

Runs on localhost. Files stay on disk; uploads are stored under a workspace
directory chosen by the user. Telemetry is disabled. API keys are optional.
"""

from __future__ import annotations

import shutil
import uuid
from pathlib import Path
from typing import Annotated, Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from paramedit import __tagline__, __version__
from paramedit.engine import EditEngine
from protocol.executor import dry_run_protocol, execute_protocol
from protocol.prompt_bridge import bridge_response_help, build_bridge_prompt
from protocol.validator import (
    discover_capabilities,
    extract_json_payload,
    validate_protocol,
)
from web.backend.settings import (
    load_api_key,
    load_settings,
    save_api_key,
    save_settings,
    settings_dir,
)

APP_ROOT = Path(__file__).resolve().parents[1]
FRONTEND_DIST = APP_ROOT / "frontend" / "dist"


def default_workspace() -> Path:
    """Lazy default so importing the app does not write under $HOME."""
    ws = settings_dir() / "workspace"
    ws.mkdir(parents=True, exist_ok=True)
    return ws

# In-memory job / history for the local session (not sent anywhere).
SESSION: dict[str, Any] = {
    "history": [],
    "errors": [],
    "timeline": [],
}

app = FastAPI(
    title="ParamEdit",
    description="Universal local AI editing toolkit — Param Web Solutions",
    version=__version__,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:8787",
        "http://localhost:8787",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _workspace(path: str | None = None) -> Path:
    if path:
        ws = Path(path).expanduser().resolve()
        ws.mkdir(parents=True, exist_ok=True)
        return ws
    settings = load_settings()
    configured = settings.get("workspace")
    if configured:
        ws = Path(str(configured)).expanduser().resolve()
        ws.mkdir(parents=True, exist_ok=True)
        return ws
    return default_workspace()


def _engine(workspace: str | None = None) -> EditEngine:
    return EditEngine(workspace=_workspace(workspace))


def _safe_under_workspace(path: Path, workspace: Path) -> Path:
    resolved = path.resolve()
    try:
        resolved.relative_to(workspace.resolve())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Path escapes workspace") from exc
    return resolved


# ---- Models ----


class InspectBody(BaseModel):
    path: str
    workspace: str | None = None
    module: str | None = None


class BridgePromptBody(BaseModel):
    instruction: str = Field(min_length=1, max_length=20000)
    path: str | None = None
    assistant: str = "chatgpt"
    workspace: str | None = None
    include_full_instructions: bool = True


class ImportPepBody(BaseModel):
    text: str = Field(min_length=1, max_length=500_000)
    selected_path: str | None = None
    workspace: str | None = None


class ExecutePepBody(BaseModel):
    document: dict[str, Any] | None = None
    text: str | None = None
    selected_path: str | None = None
    workspace: str | None = None
    dry_run: bool = False
    allow_destructive: bool = False


class SettingsBody(BaseModel):
    settings: dict[str, Any]
    api_key: str | None = None


class LocalAiBody(BaseModel):
    instruction: str
    path: str | None = None
    workspace: str | None = None
    assistant: str = "chatgpt"


class UndoBody(BaseModel):
    workspace: str | None = None


# ---- Routes ----


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "version": __version__,
        "tagline": __tagline__,
        "developer": "Param Web Solutions",
        "telemetry": False,
    }


@app.get("/api/doctor")
def doctor(workspace: str | None = None) -> dict[str, Any]:
    return _engine(workspace).doctor()


@app.get("/api/capabilities")
def capabilities() -> dict[str, Any]:
    return {
        "engine": _engine().list_capabilities(),
        "protocol": discover_capabilities(),
    }


@app.post("/api/inspect")
def inspect(body: InspectBody) -> dict[str, Any]:
    ws = _workspace(body.workspace)
    path = _safe_under_workspace(Path(body.path), ws) if Path(body.path).is_absolute() else (ws / body.path)
    path = _safe_under_workspace(path, ws)
    if not path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    info = _engine(str(ws)).inspect(path, module=body.module)
    return info.to_dict()


@app.post("/api/upload")
async def upload(
    file: Annotated[UploadFile, File()],
    workspace: Annotated[str | None, Form()] = None,
) -> dict[str, Any]:
    ws = _workspace(workspace)
    uploads = ws / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    safe_name = Path(file.filename or "upload.bin").name
    dest = uploads / f"{uuid.uuid4().hex[:8]}_{safe_name}"
    with dest.open("wb") as out:
        shutil.copyfileobj(file.file, out)
    info = _engine(str(ws)).inspect(dest)
    SESSION["timeline"].append({"type": "upload", "path": str(dest)})
    return {"path": str(dest), "info": info.to_dict()}


@app.post("/api/bridge/prompt")
def bridge_prompt(body: BridgePromptBody) -> dict[str, Any]:
    ws = _workspace(body.workspace)
    file_info = None
    selected = body.path
    if body.path:
        path = Path(body.path)
        if not path.is_absolute():
            path = ws / path
        path = _safe_under_workspace(path, ws)
        file_info = _engine(str(ws)).inspect(path).to_dict()
        selected = str(path)
    prompt = build_bridge_prompt(
        user_instruction=body.instruction,
        file_info=file_info,
        selected_path=selected,
        assistant=body.assistant,
        include_full_instructions=body.include_full_instructions,
    )
    help_text = bridge_response_help(body.assistant)
    return {"prompt": prompt, "help": help_text, "assistant": body.assistant}


@app.post("/api/pep/validate")
def pep_validate(body: ImportPepBody) -> dict[str, Any]:
    try:
        doc = extract_json_payload(body.text)
    except Exception as exc:
        return {"ok": False, "errors": [str(exc)], "warnings": [], "document": None}
    result = validate_protocol(doc, selected_file=body.selected_path)
    return result.to_dict()


@app.post("/api/pep/dry-run")
def pep_dry_run(body: ExecutePepBody) -> dict[str, Any]:
    doc = body.document
    if doc is None:
        if not body.text:
            raise HTTPException(status_code=400, detail="document or text required")
        doc = extract_json_payload(body.text)
    ws = _workspace(body.workspace)
    out = dry_run_protocol(
        doc,
        selected_file=body.selected_path,
        workspace=ws,
        engine=_engine(str(ws)),
    )
    SESSION["timeline"].append({"type": "dry_run", "success": out.get("success")})
    return out


@app.post("/api/pep/execute")
def pep_execute(body: ExecutePepBody) -> dict[str, Any]:
    doc = body.document
    if doc is None:
        if not body.text:
            raise HTTPException(status_code=400, detail="document or text required")
        doc = extract_json_payload(body.text)
    ws = _workspace(body.workspace)
    if body.dry_run:
        out = dry_run_protocol(
            doc,
            selected_file=body.selected_path,
            workspace=ws,
            engine=_engine(str(ws)),
        )
    else:
        out = execute_protocol(
            doc,
            selected_file=body.selected_path,
            workspace=ws,
            dry_run=False,
            allow_destructive=body.allow_destructive,
            engine=_engine(str(ws)),
        )
    SESSION["history"].append(out)
    SESSION["timeline"].append(
        {
            "type": "execute",
            "success": out.get("success"),
            "final_output": out.get("final_output"),
        }
    )
    if not out.get("success"):
        SESSION["errors"].append(out)
    return out


@app.post("/api/undo")
def undo(body: UndoBody) -> dict[str, Any]:
    ws = _workspace(body.workspace)
    result = _engine(str(ws)).undo()
    SESSION["timeline"].append({"type": "undo", "result": result})
    return result


@app.get("/api/session")
def session_state() -> dict[str, Any]:
    return {
        "history": SESSION["history"][-50:],
        "errors": SESSION["errors"][-50:],
        "timeline": SESSION["timeline"][-100:],
        "telemetry": False,
    }


@app.get("/api/settings")
def get_settings() -> dict[str, Any]:
    settings = load_settings()
    key = load_api_key()
    return {
        "settings": settings,
        "has_api_key": bool(key),
        "workspace_default": str(default_workspace()),
    }


@app.put("/api/settings")
def put_settings(body: SettingsBody) -> dict[str, Any]:
    saved = save_settings(body.settings)
    if body.api_key is not None:
        save_api_key(body.api_key or None)
    return {"settings": saved, "has_api_key": bool(load_api_key())}


@app.post("/api/ai/generate")
async def ai_generate(body: LocalAiBody) -> dict[str, Any]:
    """Optional Local AI / API mode — not required for Free chatbot bridge."""
    from web.backend.ai_client import generate_pep_via_ai

    settings = load_settings()
    mode = settings.get("ai_mode", "bridge")
    if mode == "bridge":
        raise HTTPException(
            status_code=400,
            detail=(
                "AI mode is set to Free chatbot bridge. "
                "Use Copy AI Prompt, or switch Settings → Local AI / API mode."
            ),
        )

    ws = _workspace(body.workspace)
    file_info = None
    selected = body.path
    if body.path:
        path = Path(body.path)
        if not path.is_absolute():
            path = ws / path
        path = _safe_under_workspace(path, ws)
        file_info = _engine(str(ws)).inspect(path).to_dict()
        selected = str(path)

    if mode == "local":
        local = settings.get("local_ai") or {}
        base_url = str(local.get("base_url") or "http://127.0.0.1:11434/v1")
        model = str(local.get("model") or "llama3.2")
        api_key = None
    else:
        api_cfg = settings.get("api") or {}
        base_url = str(api_cfg.get("base_url") or "")
        model = str(api_cfg.get("model") or "")
        api_key = load_api_key()
        if not base_url or not model:
            raise HTTPException(status_code=400, detail="Configure API base_url and model in Settings")

    try:
        return await generate_pep_via_ai(
            user_instruction=body.instruction,
            file_info=file_info,
            selected_path=selected,
            assistant=body.assistant,
            base_url=base_url,
            model=model,
            api_key=api_key,
        )
    except Exception as exc:
        SESSION["errors"].append({"type": "ai_generate", "error": str(exc)})
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/file")
def get_file(path: str, workspace: str | None = None) -> FileResponse:
    ws = _workspace(workspace)
    p = Path(path)
    if not p.is_absolute():
        p = ws / p
    p = _safe_under_workspace(p, ws)
    if not p.is_file():
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(p)


@app.get("/api/export")
def export_file(path: str, workspace: str | None = None) -> FileResponse:
    """Download an edited file (same workspace guard as /api/file)."""
    return get_file(path, workspace=workspace)


# Serve built frontend when present.
if FRONTEND_DIST.is_dir():
    assets = FRONTEND_DIST / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(FRONTEND_DIST / "index.html")

    @app.get("/{full_path:path}")
    def spa_fallback(full_path: str) -> FileResponse:
        candidate = FRONTEND_DIST / full_path
        if candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
else:

    @app.get("/")
    def index_dev() -> dict[str, Any]:
        return {
            "message": "ParamEdit API is running. Build the frontend or use Vite dev server.",
            "frontend": "cd web/frontend && npm install && npm run dev",
            "version": __version__,
            "tagline": __tagline__,
        }
