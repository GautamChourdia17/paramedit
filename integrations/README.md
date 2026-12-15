# ParamEdit AI integrations

Three ways to connect assistants — **none require a paid subscription**:

| Method | Path | Best for |
|--------|------|----------|
| Native Claude Skill | [`claude/SKILL.md`](claude/SKILL.md) (also repo-root `SKILL.md`) | Claude Code / Agent Skills with local shell |
| MCP | `paramedit mcp` + [`../references/mcp.md`](../references/mcp.md) | Cursor, Claude Desktop, other MCP clients |
| Universal Prompt Bridge | [`chatgpt/CHATGPT.md`](chatgpt/CHATGPT.md), [`gemini/GEMINI.md`](gemini/GEMINI.md), [`grok/GROK.md`](grok/GROK.md) | ChatGPT Free, Gemini, Grok, any chatbot |

Cursor rules: [`cursor/rules/paramedit.mdc`](cursor/rules/paramedit.mdc).

Protocol schema: [`../protocol/schema.json`](../protocol/schema.json).

## Free chatbot workflow

1. Open the ParamEdit web UI (`paramedit web` or `web/` stack).
2. Select a local file and describe edits.
3. **Copy AI Prompt** → paste into ChatGPT Free / Gemini / Grok / Claude Free.
4. Paste the assistant's PEP JSON back into ParamEdit.
5. Validate → dry-run → confirm → execute locally → export.

No unofficial ChatGPT endpoints, no cookie extraction, no subscription bypass.
