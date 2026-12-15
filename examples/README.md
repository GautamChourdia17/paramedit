# ParamEdit examples

Generate sample assets in tests, or create quick locals:

```bash
# Image
python - <<'PY'
from PIL import Image
Image.new("RGB", (640, 360), (30, 90, 160)).save("examples/images/sample.png")
print("wrote examples/images/sample.png")
PY

paramedit image resize examples/images/sample.png --width 320 --json
```

```bash
# Document
paramedit document create --title "Demo Report" --text "Hello from ParamEdit" -o examples/docs/demo.docx --json
```

```bash
# MCP
# See mcp_config.json for client wiring; then: paramedit mcp
```
