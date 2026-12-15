# Spreadsheet module

Requires: `pip install 'paramedit[spreadsheet]'`

## Operations

| Op | CLI |
|----|-----|
| create | `paramedit spreadsheet create -o book.xlsx` |
| import-csv | `paramedit spreadsheet import-csv data.csv` |
| export-csv | `paramedit spreadsheet export-csv book.xlsx` |
| clean | `paramedit spreadsheet clean book.xlsx` |

Engine/MCP: write_cells, formula, format, table, chart.
