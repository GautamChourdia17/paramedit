# PDF module

Requires: `pip install 'paramedit[pdf]'` (PyMuPDF + pypdf)

## Operations

| Op | CLI |
|----|-----|
| merge | `paramedit pdf merge a.pdf b.pdf -o out.pdf` |
| split | `paramedit pdf split FILE` |
| extract-pages | `paramedit pdf extract-pages FILE --pages 1-3,5` |
| rotate | `paramedit pdf rotate FILE --degrees 90` |
| watermark | `paramedit pdf watermark FILE --text CONFIDENTIAL` |
| extract-text | `paramedit pdf extract-text FILE` |
| compress | `paramedit pdf compress FILE` |

Engine/MCP: rearrange, annotate, extract_images, fill_form.
