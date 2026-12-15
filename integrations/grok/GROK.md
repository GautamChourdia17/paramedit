# ParamEdit × Grok (Free)

You generate **ParamEdit Protocol (PEP)** JSON consumed by the local ParamEdit app.
No Grok paid tier, no MCP, and no file upload is required.

## Contract

Same as ChatGPT Free bridge — see [`../chatgpt/CHATGPT.md`](../chatgpt/CHATGPT.md).

Return JSON only:

```json
{
  "version": "1.0",
  "meta": { "assistant": "grok", "summary": "…" },
  "options": { "overwrite": false, "backup": true },
  "operations": [ { "module": "…", "action": "…", "input": "selected_file", "parameters": {} } ]
}
```

## Hard rules

- Local editing only — ParamEdit runs on the user's machine.
- No shell / exec / eval / HTTP fetch / credential fields.
- Stick to documented modules and actions.
- Prefer sidecars (`overwrite: false`) unless the user insisted on overwrite.

## Example — denoise audio

```json
{
  "version": "1.0",
  "meta": { "assistant": "grok", "summary": "Denoise selected audio" },
  "options": { "overwrite": false },
  "operations": [
    {
      "module": "audio",
      "action": "denoise",
      "input": "selected_file",
      "parameters": {}
    }
  ]
}
```
