# Third-party dependency licenses

ParamEdit (MIT) depends on optional third-party packages. Install only the extras you need.
License names below are indicative — always verify with the package metadata you install.

| Package | Typical license | Used for |
|---------|-----------------|----------|
| click | BSD-3-Clause | CLI |
| rich | MIT | CLI formatting (optional UX) |
| Pillow | HPND-like | Image editing |
| numpy | BSD | Image/audio arrays |
| opencv-python-headless | Apache-2.0 | Optional CV ops |
| rembg | MIT | Optional background removal |
| pydub | MIT | Optional audio helpers |
| openai-whisper | MIT | Optional local transcription |
| python-docx | MIT | Word documents |
| PyMuPDF | AGPL-3.0 / commercial | PDF editing — review compliance for your distribution |
| pypdf | BSD-3-Clause | PDF forms / utilities |
| openpyxl | MIT | Excel |
| pandas | BSD-3-Clause | Spreadsheet cleaning |
| python-pptx | MIT | PowerPoint |
| mcp | MIT | Optional MCP server |
| jsonschema | MIT | ParamEdit Protocol validation |
| fastapi | MIT | Optional local web API |
| uvicorn | BSD-3-Clause | Optional local web server |
| httpx | BSD-3-Clause | Optional Local AI / API mode |
| python-multipart | Apache-2.0 | Optional web uploads |
| React | MIT | Optional web UI |
| Vite | MIT | Optional web UI build |

### System tools

| Tool | Notes |
|------|-------|
| FFmpeg | LGPL/GPL depending on build — install via system package manager |
| Pandoc | GPL-2.0 — optional DOCX→PDF |

**Important:** PyMuPDF is AGPL-licensed. If you distribute a combined work that includes PyMuPDF, ensure your compliance strategy (AGPL obligations or a commercial PyMuPDF license). ParamEdit treats PDF support as an **optional extra**.
