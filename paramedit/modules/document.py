"""Word document editing via python-docx (+ optional Pandoc)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from paramedit.modules.base import EditModule
from paramedit.types import Capability, EditOptions, EditResult, FileInfo
from paramedit.utils.deps import require_module
from paramedit.utils.subprocess_safe import run_command, which_allowed


class DocumentModule(EditModule):
    name = "document"

    def capabilities(self) -> list[Capability]:
        return [
            Capability("create", self.name, "Create a new Word document", requires=["python-docx"]),
            Capability("replace", self.name, "Find and replace text", requires=["python-docx"]),
            Capability("add_heading", self.name, "Add a heading", requires=["python-docx"]),
            Capability("add_paragraph", self.name, "Add a paragraph", requires=["python-docx"]),
            Capability("add_table", self.name, "Insert a table", requires=["python-docx"]),
            Capability("add_image", self.name, "Insert an image", requires=["python-docx"]),
            Capability("set_style", self.name, "Apply basic formatting to runs", requires=["python-docx"]),
            Capability("report", self.name, "Generate a simple report document", requires=["python-docx"]),
            Capability(
                "to_pdf",
                self.name,
                "Convert DOCX to PDF via Pandoc",
                status="experimental",
                requires=["pandoc"],
            ),
        ]

    def _docx(self):
        return require_module("docx", extra="document", feature="Document editing")

    def inspect(self, path: Path) -> FileInfo:
        Document = self._docx().Document
        doc = Document(str(path))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        return FileInfo(
            path=str(path),
            exists=True,
            size_bytes=path.stat().st_size,
            mime_hint="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            module=self.name,
            details={
                "paragraphs": len(doc.paragraphs),
                "tables": len(doc.tables),
                "preview": paragraphs[:5],
            },
        )

    def edit(self, operation: str, paths: list[Path], options: EditOptions, **kwargs: Any) -> EditResult:
        op = operation.lower().replace("-", "_")
        handlers = {
            "create": self._create,
            "replace": self._replace,
            "find_replace": self._replace,
            "add_heading": self._add_heading,
            "add_paragraph": self._add_paragraph,
            "add_table": self._add_table,
            "add_image": self._add_image,
            "set_style": self._set_style,
            "report": self._report,
            "to_pdf": self._to_pdf,
        }
        if op not in handlers:
            return EditResult(
                success=False,
                operation=operation,
                module=self.name,
                input_paths=[str(p) for p in paths],
                output_path=None,
                error=f"Unknown document operation: {operation}",
            )
        return handlers[op](paths, options, **kwargs)

    def _create(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        Document = self._docx().Document
        out = options.output or (paths[0] if paths else Path("document.docx"))
        if out.suffix.lower() != ".docx":
            out = out.with_suffix(".docx")
        if options.dry_run:
            return self.finish(
                operation="create",
                paths=paths or [out],
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("create", out),
            )
        doc = Document()
        title = str(kw.get("title", "ParamEdit Document"))
        body = str(kw.get("text", kw.get("body", "")))
        doc.add_heading(title, level=1)
        if body:
            doc.add_paragraph(body)
        out.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(out))
        return self.finish(
            operation="create",
            paths=paths or [out],
            output=out,
            backup=None,
            options=options,
            message=f"Created document: {out.name}",
        )

    def _replace(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        find = str(kw.get("find", ""))
        replace = str(kw.get("replace", ""))
        if not find:
            return self.finish(
                operation="replace",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error="Provide --find text",
            )
        Document = self._docx().Document
        out, backup = self.prepare_output(src, options, operation="replace")
        if options.dry_run:
            return self.finish(
                operation="replace",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("replace", out),
            )
        doc = Document(str(src))
        count = 0
        for p in doc.paragraphs:
            if find in p.text:
                for run in p.runs:
                    if find in run.text:
                        run.text = run.text.replace(find, replace)
                        count += 1
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    if find in cell.text:
                        for p in cell.paragraphs:
                            for run in p.runs:
                                if find in run.text:
                                    run.text = run.text.replace(find, replace)
                                    count += 1
        doc.save(str(out))
        return self.finish(
            operation="replace",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Replaced {count} occurrence(s)",
            details={"find": find, "replace": replace, "count": count},
        )

    def _add_heading(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        text = str(kw.get("text", "Heading"))
        level = int(kw.get("level", 1))
        Document = self._docx().Document
        out, backup = self.prepare_output(src, options, operation="add_heading")
        if options.dry_run:
            return self.finish(
                operation="add_heading",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("add_heading", out),
            )
        doc = Document(str(src))
        doc.add_heading(text, level=level)
        doc.save(str(out))
        return self.finish(
            operation="add_heading",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Added heading: {text}",
        )

    def _add_paragraph(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        text = str(kw.get("text", ""))
        Document = self._docx().Document
        out, backup = self.prepare_output(src, options, operation="add_paragraph")
        if options.dry_run:
            return self.finish(
                operation="add_paragraph",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("add_paragraph", out),
            )
        doc = Document(str(src))
        doc.add_paragraph(text)
        doc.save(str(out))
        return self.finish(
            operation="add_paragraph",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message="Paragraph added",
        )

    def _add_table(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        rows = int(kw.get("rows", 2))
        cols = int(kw.get("cols", 2))
        data = kw.get("data")  # optional list[list[str]]
        Document = self._docx().Document
        out, backup = self.prepare_output(src, options, operation="add_table")
        if options.dry_run:
            return self.finish(
                operation="add_table",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("add_table", out),
            )
        doc = Document(str(src))
        table = doc.add_table(rows=rows, cols=cols)
        table.style = "Table Grid"
        if data:
            for r, row in enumerate(data[:rows]):
                for c, val in enumerate(row[:cols]):
                    table.cell(r, c).text = str(val)
        doc.save(str(out))
        return self.finish(
            operation="add_table",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Added {rows}x{cols} table",
        )

    def _add_image(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        image = kw.get("image")
        if not image and len(paths) > 1:
            image = str(paths[1])
        if not image:
            return self.finish(
                operation="add_image",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error="Provide --image path",
            )
        Document = self._docx().Document
        Inches = require_module("docx.shared", extra="document", feature="Document images").Inches
        out, backup = self.prepare_output(src, options, operation="add_image")
        if options.dry_run:
            return self.finish(
                operation="add_image",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("add_image", out),
            )
        doc = Document(str(src))
        width = float(kw.get("width", 4.0))
        doc.add_picture(str(image), width=Inches(width))
        doc.save(str(out))
        return self.finish(
            operation="add_image",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message="Image inserted",
        )

    def _set_style(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        bold = bool(kw.get("bold", False))
        italic = bool(kw.get("italic", False))
        Document = self._docx().Document
        out, backup = self.prepare_output(src, options, operation="set_style")
        if options.dry_run:
            return self.finish(
                operation="set_style",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("set_style", out),
            )
        doc = Document(str(src))
        for p in doc.paragraphs:
            for run in p.runs:
                if bold:
                    run.bold = True
                if italic:
                    run.italic = True
        doc.save(str(out))
        return self.finish(
            operation="set_style",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message="Formatting applied",
        )

    def _report(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        Document = self._docx().Document
        out = options.output or (paths[0] if paths else Path("report.docx"))
        if out.suffix.lower() != ".docx":
            out = out.with_suffix(".docx")
        title = str(kw.get("title", "ParamEdit Report"))
        sections = kw.get("sections") or [
            {"heading": "Summary", "body": str(kw.get("summary", "Generated by ParamEdit."))},
            {"heading": "Details", "body": str(kw.get("details", ""))},
        ]
        if options.dry_run:
            return self.finish(
                operation="report",
                paths=paths or [out],
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("report", out),
            )
        doc = Document()
        doc.add_heading(title, 0)
        for section in sections:
            doc.add_heading(str(section.get("heading", "Section")), level=1)
            doc.add_paragraph(str(section.get("body", "")))
        out.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(out))
        return self.finish(
            operation="report",
            paths=paths or [out],
            output=out,
            backup=None,
            options=options,
            message=f"Report written to {out.name}",
        )

    def _to_pdf(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        if not which_allowed("pandoc"):
            return self.finish(
                operation="to_pdf",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error="Pandoc not found. Install: brew install pandoc",
            )
        out, backup = self.prepare_output(
            src, options, suffix=".pdf", tag="converted", operation="to_pdf"
        )
        if options.dry_run:
            return self.finish(
                operation="to_pdf",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("to_pdf", out),
            )
        result = run_command(["pandoc", str(src), "-o", str(out)], timeout=300)
        ok = result.ok and out.exists()
        return self.finish(
            operation="to_pdf",
            paths=paths,
            output=out if ok else None,
            backup=backup if ok else None,
            options=options,
            success=ok,
            message="Converted to PDF" if ok else (result.stderr or "pandoc failed"),
            error=None if ok else (result.stderr or "pandoc failed"),
        )
