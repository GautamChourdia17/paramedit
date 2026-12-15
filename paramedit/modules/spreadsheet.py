"""Spreadsheet editing via openpyxl and pandas."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from paramedit.modules.base import EditModule
from paramedit.types import Capability, EditOptions, EditResult, FileInfo
from paramedit.utils.deps import require_module


class SpreadsheetModule(EditModule):
    name = "spreadsheet"

    def capabilities(self) -> list[Capability]:
        return [
            Capability("create", self.name, "Create a new workbook", requires=["openpyxl"]),
            Capability("write_cells", self.name, "Write cell values", requires=["openpyxl"]),
            Capability("formula", self.name, "Add formulas", requires=["openpyxl"]),
            Capability("format", self.name, "Modify cell formatting", requires=["openpyxl"]),
            Capability("table", self.name, "Create an Excel table", requires=["openpyxl"]),
            Capability("chart", self.name, "Generate a chart", requires=["openpyxl"]),
            Capability("clean", self.name, "Clean dataset with pandas", requires=["pandas"]),
            Capability("import_csv", self.name, "Import CSV to XLSX", requires=["pandas", "openpyxl"]),
            Capability("export_csv", self.name, "Export sheet to CSV", requires=["pandas", "openpyxl"]),
        ]

    def _openpyxl(self):
        return require_module("openpyxl", extra="spreadsheet", feature="Spreadsheet editing")

    def inspect(self, path: Path) -> FileInfo:
        if path.suffix.lower() == ".csv":
            return FileInfo(
                path=str(path),
                exists=True,
                size_bytes=path.stat().st_size,
                mime_hint="text/csv",
                module=self.name,
                details={"format": "csv"},
            )
        openpyxl = self._openpyxl()
        wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
        try:
            sheets = {}
            for name in wb.sheetnames:
                ws = wb[name]
                sheets[name] = {"dimensions": ws.dimensions}
        finally:
            wb.close()
        return FileInfo(
            path=str(path),
            exists=True,
            size_bytes=path.stat().st_size,
            mime_hint="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            module=self.name,
            details={"sheets": sheets},
        )

    def edit(self, operation: str, paths: list[Path], options: EditOptions, **kwargs: Any) -> EditResult:
        op = operation.lower().replace("-", "_")
        handlers = {
            "create": self._create,
            "write_cells": self._write_cells,
            "formula": self._formula,
            "format": self._format,
            "table": self._table,
            "chart": self._chart,
            "clean": self._clean,
            "import_csv": self._import_csv,
            "export_csv": self._export_csv,
        }
        if op not in handlers:
            return EditResult(
                success=False,
                operation=operation,
                module=self.name,
                input_paths=[str(p) for p in paths],
                output_path=None,
                error=f"Unknown spreadsheet operation: {operation}",
            )
        return handlers[op](paths, options, **kwargs)

    def _create(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        openpyxl = self._openpyxl()
        out = options.output or (paths[0] if paths else Path("workbook.xlsx"))
        if out.suffix.lower() != ".xlsx":
            out = out.with_suffix(".xlsx")
        if options.dry_run:
            return self.finish(
                operation="create",
                paths=paths or [out],
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("create", out),
            )
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = str(kw.get("sheet", "Sheet1"))
        data = kw.get("data")
        if data:
            for r, row in enumerate(data, start=1):
                for c, val in enumerate(row, start=1):
                    ws.cell(r, c, val)
        out.parent.mkdir(parents=True, exist_ok=True)
        wb.save(str(out))
        return self.finish(
            operation="create",
            paths=paths or [out],
            output=out,
            backup=None,
            options=options,
            message=f"Created workbook {out.name}",
        )

    def _write_cells(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        cells = kw.get("cells") or {}
        if not cells:
            return self.finish(
                operation="write_cells",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error="Provide cells dict e.g. {'A1': 'Hello'}",
            )
        openpyxl = self._openpyxl()
        out, backup = self.prepare_output(src, options, operation="write_cells")
        if options.dry_run:
            return self.finish(
                operation="write_cells",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("write_cells", out),
            )
        wb = openpyxl.load_workbook(str(src))
        ws = wb[kw["sheet"]] if kw.get("sheet") else wb.active
        for addr, value in cells.items():
            ws[addr] = value
        wb.save(str(out))
        return self.finish(
            operation="write_cells",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Wrote {len(cells)} cell(s)",
        )

    def _formula(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        cell = str(kw.get("cell", "A1"))
        formula = str(kw.get("formula", ""))
        if not formula.startswith("="):
            formula = "=" + formula
        openpyxl = self._openpyxl()
        out, backup = self.prepare_output(src, options, operation="formula")
        if options.dry_run:
            return self.finish(
                operation="formula",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("formula", out),
            )
        wb = openpyxl.load_workbook(str(src))
        ws = wb.active
        ws[cell] = formula
        wb.save(str(out))
        return self.finish(
            operation="formula",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Set {cell} to {formula}",
        )

    def _format(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        cell = str(kw.get("cell", "A1"))
        openpyxl = self._openpyxl()
        Font = require_module("openpyxl.styles", extra="spreadsheet", feature="Formatting").Font
        PatternFill = require_module(
            "openpyxl.styles", extra="spreadsheet", feature="Formatting"
        ).PatternFill
        out, backup = self.prepare_output(src, options, operation="format")
        if options.dry_run:
            return self.finish(
                operation="format",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("format", out),
            )
        wb = openpyxl.load_workbook(str(src))
        ws = wb.active
        target = ws[cell]
        if kw.get("bold"):
            target.font = Font(bold=True, color=kw.get("color", "000000"))
        if kw.get("fill"):
            target.fill = PatternFill("solid", fgColor=str(kw["fill"]).lstrip("#"))
        if kw.get("number_format"):
            target.number_format = str(kw["number_format"])
        wb.save(str(out))
        return self.finish(
            operation="format",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Formatted {cell}",
        )

    def _table(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        ref = str(kw.get("ref", "A1:C3"))
        name = str(kw.get("name", "Table1"))
        openpyxl = self._openpyxl()
        Table = require_module("openpyxl.worksheet.table", extra="spreadsheet", feature="Tables").Table
        TableStyleInfo = require_module(
            "openpyxl.worksheet.table", extra="spreadsheet", feature="Tables"
        ).TableStyleInfo
        out, backup = self.prepare_output(src, options, operation="table")
        if options.dry_run:
            return self.finish(
                operation="table",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("table", out),
            )
        wb = openpyxl.load_workbook(str(src))
        ws = wb.active
        table = Table(displayName=name, ref=ref)
        table.tableStyleInfo = TableStyleInfo(
            name="TableStyleMedium2",
            showFirstColumn=False,
            showLastColumn=False,
            showRowStripes=True,
            showColumnStripes=False,
        )
        ws.add_table(table)
        wb.save(str(out))
        return self.finish(
            operation="table",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Created table {name}",
        )

    def _chart(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        openpyxl = self._openpyxl()
        BarChart = require_module("openpyxl.chart", extra="spreadsheet", feature="Charts").BarChart
        Reference = require_module("openpyxl.chart", extra="spreadsheet", feature="Charts").Reference
        out, backup = self.prepare_output(src, options, operation="chart")
        data_ref = str(kw.get("data", "B1:B5"))
        cats_ref = str(kw.get("categories", "A1:A5"))
        if options.dry_run:
            return self.finish(
                operation="chart",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("chart", out),
            )
        wb = openpyxl.load_workbook(str(src))
        ws = wb.active
        chart = BarChart()
        chart.title = str(kw.get("title", "Chart"))
        data = Reference(ws, range_string=data_ref)
        cats = Reference(ws, range_string=cats_ref)
        chart.add_data(data, titles_from_data=bool(kw.get("titles_from_data", False)))
        chart.set_categories(cats)
        ws.add_chart(chart, str(kw.get("anchor", "E2")))
        wb.save(str(out))
        return self.finish(
            operation="chart",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message="Chart added",
        )

    def _clean(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        pd = require_module("pandas", extra="spreadsheet", feature="Dataset cleaning")
        out, backup = self.prepare_output(
            src,
            options,
            suffix=src.suffix if src.suffix.lower() in {".xlsx", ".csv"} else ".xlsx",
            tag="cleaned",
            operation="clean",
        )
        if options.dry_run:
            return self.finish(
                operation="clean",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("clean", out),
            )
        if src.suffix.lower() == ".csv":
            df = pd.read_csv(src)
        else:
            df = pd.read_excel(src)
        before = len(df)
        df = df.drop_duplicates()
        df = df.dropna(how="all")
        if kw.get("strip_strings", True):
            obj_cols = df.select_dtypes(include=["object"]).columns
            for col in obj_cols:
                df[col] = df[col].map(lambda v: v.strip() if isinstance(v, str) else v)
        if out.suffix.lower() == ".csv":
            df.to_csv(out, index=False)
        else:
            df.to_excel(out, index=False)
        return self.finish(
            operation="clean",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message="Dataset cleaned",
            details={"rows_before": before, "rows_after": len(df)},
        )

    def _import_csv(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        pd = require_module("pandas", extra="spreadsheet", feature="CSV import")
        out = options.output or src.with_suffix(".xlsx")
        if options.dry_run:
            return self.finish(
                operation="import_csv",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("import_csv", out),
            )
        df = pd.read_csv(src)
        df.to_excel(out, index=False)
        return self.finish(
            operation="import_csv",
            paths=paths,
            output=out,
            backup=None,
            options=options,
            message=f"Imported CSV → {out.name}",
            details={"rows": len(df)},
        )

    def _export_csv(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        pd = require_module("pandas", extra="spreadsheet", feature="CSV export")
        out, backup = self.prepare_output(
            src, options, suffix=".csv", tag="export", operation="export_csv"
        )
        if options.dry_run:
            return self.finish(
                operation="export_csv",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("export_csv", out),
            )
        sheet = kw.get("sheet")
        df = pd.read_excel(src, sheet_name=sheet) if sheet else pd.read_excel(src)
        if isinstance(df, dict):
            # Multiple sheets — export first
            first = next(iter(df.values()))
            first.to_csv(out, index=False)
            rows = len(first)
        else:
            df.to_csv(out, index=False)
            rows = len(df)
        return self.finish(
            operation="export_csv",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Exported CSV ({rows} rows)",
        )
