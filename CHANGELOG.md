# Changelog

All notable changes to ParamEdit will be documented in this file.

## [1.1.0] — 2026-12-15

### Added

- **ParamEdit Protocol (PEP)** — `protocol/schema.json`, validator, executor, examples
- **Universal Prompt Bridge** for ChatGPT Free, Gemini, Grok, Claude Free (manual copy/paste; no paid API required)
- AI integration docs under `integrations/` (Claude Skill, ChatGPT, Gemini, Grok, Cursor rules)
- Local **React + TypeScript + FastAPI** web application (`web/`) with drag-drop, preview, timeline, undo/export, themes
- Optional **Local AI** (Ollama / LM Studio) and **API** modes — never mandatory
- CLI: `paramedit pep validate|run|capabilities`, `paramedit web`
- Strict validation rejecting shell/exec keys, path traversal, and unconfirmed destructive ops
- Web API tests and frontend build job in CI

### Security

- Telemetry forced off in web settings
- Workspace-scoped uploads and file serving
- Optional API keys in `~/.paramedit/secrets.json`

## [1.0.0] — 2026-12-15

### Added

- Universal editing engine with modules for image, video, audio, document, PDF, spreadsheet, presentation, and code
- `paramedit` CLI with JSON output for AI agents
- Claude Agent Skill (`SKILL.md`) with progressive reference loading
- Optional MCP stdio server (`paramedit mcp`)
- Automatic backups, undo history, dry-run mode, workspace path guards
- Optional extras for Pillow, OpenCV, rembg, Whisper, Office/PDF libraries
- GitHub Actions CI, contribution guides, and examples

### Known limitations

- Background removal (`rembg`) and Whisper transcription are experimental and optional
- DOCX→PDF requires Pandoc and is marked experimental
- Video transitions depend on compatible FFmpeg filter support
- Form filling supports AcroForm fields via pypdf where the PDF allows it
