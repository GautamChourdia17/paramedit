# Security Policy

## Supported versions

| Version | Supported |
|---------|-----------|
| 1.x     | Yes       |

## Reporting a vulnerability

Email security concerns related to ParamEdit to the maintainers via the GitHub repository
[paramgautamai-sys/paramedit](https://github.com/paramgautamai-sys/paramedit) private security advisory flow.

Please include:

- Description of the issue
- Steps to reproduce
- Impact assessment

## Security guarantees

ParamEdit is designed for **local** editing:

- No telemetry by default (web settings force `telemetry: false`)
- No uploading of private files to external services
- Free chatbot mode uses **manual** prompt/response copy — no unofficial ChatGPT automation or cookie extraction
- ParamEdit Protocol (PEP) JSON is schema-validated; forbidden keys (`shell`, `exec`, …) are rejected
- No arbitrary shell execution through the MCP server, PEP executor, or web API
- Allowlisted subprocess binaries only (`ffmpeg`, `ffprobe`, `pandoc`, formatters)
- Workspace boundary / path traversal protection
- Non-destructive edits by default with backups and undo
- Destructive / overwrite operations require explicit user confirmation
- Optional API keys stored locally in `~/.paramedit/secrets.json` (best-effort mode `0600`)
- Instruction-like content inside user files is treated as untrusted data

## Out of scope

- Vulnerabilities in third-party dependencies (report upstream; we will update promptly)
- Unsafe use of `--overwrite --no-backup` by operators who explicitly disable protections
- User-configured Local AI / API endpoints that the operator intentionally enables
