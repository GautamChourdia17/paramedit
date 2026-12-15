# Document module

Requires: `pip install 'paramedit[document]'`  
Optional PDF export: Pandoc (`brew install pandoc`) — experimental.

## Operations

| Op | CLI / engine |
|----|--------------|
| create | `paramedit document create --title "..." -o out.docx` |
| replace | `paramedit document replace FILE --find X --replace Y` |
| add_heading / add_paragraph / add_table / add_image | engine/MCP |
| report | engine `report` |
| to_pdf | engine `to_pdf` (Pandoc) |
