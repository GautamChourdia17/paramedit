## Summary
- 

## Module / area
- [ ] image
- [ ] video
- [ ] audio
- [ ] document / pdf / spreadsheet / presentation
- [ ] code
- [ ] CLI / MCP / skill docs
- [ ] PEP protocol / Prompt Bridge
- [ ] Web UI / API

## Test plan
- [ ] `pytest` passes locally
- [ ] New capability has tests that check output file contents
- [ ] Docs / SKILL / integrations updated if needed
- [ ] CHANGELOG updated
- [ ] Frontend builds (`cd web/frontend && npm run build`) if UI changed

## Safety checklist
- [ ] Default remains non-destructive
- [ ] No `shell=True` / arbitrary command execution
- [ ] Optional heavy deps stay lazy-loaded
- [ ] No secrets, API keys, or personal paths committed
