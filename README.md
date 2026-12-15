# ParamEdit

**One Skill. Unlimited Editing.**

[![CI](https://github.com/paramgautamai-sys/paramedit/actions/workflows/ci.yml/badge.svg)](https://github.com/paramgautamai-sys/paramedit/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![MCP](https://img.shields.io/badge/MCP-optional-green.svg)](references/mcp.md)
[![Web](https://img.shields.io/badge/Web-local%20UI-teal.svg)](web/)

Universal **open-source** AI editing toolkit for **Claude, ChatGPT Free, Gemini, Grok, Cursor**, and other assistants.

Works as a **Claude Skill**, optional **MCP server**, **CLI**, **ParamEdit Protocol (PEP)** JSON engine, and a **local React + FastAPI** web app with a **Universal Prompt Bridge** for free chatbots.

Developed by **[Param Web Solutions](https://github.com/paramgautamai-sys)** · GitHub: [`paramgautamai-sys/paramedit`](https://github.com/paramgautamai-sys/paramedit) · Version **1.1.0**

> Files stay on your machine. No paid ChatGPT Plus / Claude Pro / API subscription is required for Free chatbot mode. ParamEdit does **not** automate unofficial ChatGPT endpoints or extract session cookies.

![ParamEdit local web UI](assets/screenshots/web-ui.svg)

## Integration methods

| Method | Who it’s for | Paid API? |
|--------|----------------|-----------|
| **Native Claude Skill** | Claude Code / Agent Skills | No |
| **MCP** | Cursor, Claude Desktop, MCP clients | No |
| **Universal Prompt Bridge** | ChatGPT Free, Gemini, Grok, Claude Free | No |
| **Local AI** (optional) | Ollama, LM Studio, OpenAI-compatible | No (local) |
| **API mode** (optional) | Your own provider keys | Optional |

Bridge docs: [`integrations/`](integrations/) · Protocol: [`protocol/`](protocol/)

### Free chatbot workflow (ChatGPT Free, etc.)

1. Start the local web UI (`paramedit web` or Vite + API).
2. Select a local file and describe the edit.
3. Click **Copy AI prompt** and paste into ChatGPT Free / Gemini / Grok.
4. Paste the assistant’s **PEP JSON** back into ParamEdit.
5. Validate → dry-run → confirm if needed → **Execute** locally → **Export**.

Instruction file for ChatGPT: [`integrations/chatgpt/CHATGPT.md`](integrations/chatgpt/CHATGPT.md).

## Editing capabilities

| Module | Capabilities |
|--------|----------------|
| **Image** | Resize, crop, rotate, compress, adjust, watermark, filters, combine, convert, transparent PNG; optional rembg |
| **Video** | Trim, split, merge, speed, aspect presets, compress, thumbnails, extract audio |
| **Audio** | Trim, merge, denoise, normalize, fade, speed/pitch, convert, waveform; optional Whisper |
| **Document** | Create/edit DOCX, find/replace, tables, images, reports; optional Pandoc→PDF |
| **PDF** | Merge/split, extract/rearrange/rotate pages, watermarks, text/images, forms, compress |
| **Spreadsheet** | Excel create/edit, formulas, tables, charts, clean, CSV import/export |
| **Presentation** | Create/edit PPTX, slides, text/images/shapes, tables, charts, themes |
| **Code** | Patch, project search/replace, syntax check, diffs, format, backups |
| **Batch / convert** | Sequential PEP operations; per-module convert actions |

## Quick install

```bash
# Core CLI + PEP validator
pip install -e .

# Recommended editing extras + local web API
pip install -e '.[image,pdf,document,spreadsheet,presentation,web]'

# System tools (macOS example)
brew install ffmpeg
```

Extras: `image-cv`, `image-ai`, `audio`, `audio-ai`, `mcp`, `all`, `dev`.

Setup scripts: [`scripts/setup_macos.sh`](scripts/setup_macos.sh), [`scripts/setup_linux.sh`](scripts/setup_linux.sh), [`scripts/setup_windows.ps1`](scripts/setup_windows.ps1).

### Local web application

```bash
# Terminal 1 — API (localhost only)
pip install -e '.[web,image,pdf]'
paramedit web --host 127.0.0.1 --port 8787

# Terminal 2 — UI (dev)
cd web/frontend && npm install && npm run dev
# open http://127.0.0.1:5173
```

Production-style (API serves built UI):

```bash
cd web/frontend && npm install && npm run build
paramedit web
# open http://127.0.0.1:8787
```

UI includes: drag-and-drop upload, preview, AI assistant selector, copy prompt, import PEP JSON, timeline, before/after, undo, export, progress, error log, settings/dependency doctor, light/dark themes.

## CLI

```bash
paramedit doctor
paramedit capabilities
paramedit inspect photo.png --json

paramedit image resize photo.png --width 1080
paramedit video trim video.mp4 --start 5 --end 20
paramedit pdf merge first.pdf second.pdf -o merged.pdf

# ParamEdit Protocol
paramedit pep validate protocol/examples/image_resize.json --selected photo.png
paramedit pep run protocol/examples/image_resize.json --selected photo.png --json
paramedit undo
```

## Claude Skill

1. `pip install 'paramedit[…]'`
2. Install skill so `SKILL.md` is discoverable (also mirrored at [`integrations/claude/SKILL.md`](integrations/claude/SKILL.md)).
3. Ask Claude to edit a file — it should run `paramedit … --json` or emit/run PEP.

## MCP server

```bash
pip install 'paramedit[mcp]'
paramedit mcp
```

See [`references/mcp.md`](references/mcp.md) and [`examples/mcp_config.json`](examples/mcp_config.json).

## ParamEdit Protocol (PEP)

Standard JSON instructions validated before any execute:

```json
{
  "version": "1.0",
  "operations": [
    {
      "module": "image",
      "action": "resize",
      "input": "selected_file",
      "parameters": { "width": 1080, "height": 1080 }
    }
  ]
}
```

- Schema: [`protocol/schema.json`](protocol/schema.json)
- Validator: [`protocol/validator.py`](protocol/validator.py)
- Examples: [`protocol/examples/`](protocol/examples/)

AI JSON never runs shell commands or escapes the workspace. Destructive ops require confirmation.

## Privacy and security

- Process files locally; no automatic uploads
- Preserve originals (`*_edited` sidecars) + `.paramedit/backups/`
- Workspace path guards; allowlisted subprocesses only
- Strict PEP schema validation
- Destructive ops need approval
- Telemetry **disabled by default** (forced off in web settings)
- Optional API keys stored in `~/.paramedit/secrets.json` (mode 600)

See [`SECURITY.md`](SECURITY.md).

## Hardware notes (Apple Silicon M1, 8 GB)

- Lazy module imports / optional extras
- Streaming-friendly FFmpeg paths; no Docker or dedicated GPU required
- Prefer Whisper `tiny` if using `audio-ai`
- Web UI lazy-loads previews; keep heavy AI extras optional

Supports **macOS, Windows, and Linux**.

## Capability matrix / unsupported notes

| Capability | Status |
|------------|--------|
| Core image (Pillow) | Supported |
| OpenCV helpers | Optional |
| rembg | Experimental / optional |
| Video/audio (FFmpeg) | Supported (system binary) |
| Whisper | Experimental / optional |
| DOCX / XLSX / PPTX | Supported |
| DOCX→PDF (Pandoc) | Experimental |
| PDF (PyMuPDF) | Supported (AGPL — see third-party licenses) |
| Code patch / format | Supported |
| MCP stdio | Optional |
| Free chatbot Prompt Bridge | Supported (manual copy/paste) |
| Ollama / LM Studio | Optional Local AI mode |
| Cloud API providers | Optional — user-supplied keys only |
| Unofficial ChatGPT automation | **Not supported** (by design) |

## Development

```bash
pip install -e '.[dev,all]'
pytest
cd web/frontend && npm install && npm run build
ruff check paramedit protocol web/backend tests
```

## Community

- [Contributing](CONTRIBUTING.md)
- [Code of Conduct](CODE_OF_CONDUCT.md)
- [Security policy](SECURITY.md)
- [Changelog](CHANGELOG.md)

## License

MIT © Param Web Solutions. See [`LICENSE`](LICENSE) and [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md).
