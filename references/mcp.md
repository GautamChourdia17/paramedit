# MCP server

```bash
pip install 'paramedit[mcp]'
paramedit mcp
```

## Claude Desktop / MCP client config

```json
{
  "mcpServers": {
    "paramedit": {
      "command": "paramedit",
      "args": ["mcp"]
    }
  }
}
```

## Tools

- `inspect_file`, `list_capabilities`
- `edit_image`, `edit_video`, `edit_audio`
- `edit_document`, `edit_pdf`, `edit_spreadsheet`, `edit_presentation`, `edit_code`
- `preview_changes`, `undo_edit`, `verify_output`

Security: stdio only; no arbitrary shell tool; no network upload tools.
