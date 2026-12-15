"""PowerPoint editing via python-pptx."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from paramedit.modules.base import EditModule
from paramedit.types import Capability, EditOptions, EditResult, FileInfo
from paramedit.utils.deps import require_module


class PresentationModule(EditModule):
    name = "presentation"

    def capabilities(self) -> list[Capability]:
        return [
            Capability("create", self.name, "Create a new presentation", requires=["python-pptx"]),
            Capability("add_slide", self.name, "Add a slide", requires=["python-pptx"]),
            Capability("remove_slide", self.name, "Remove a slide by index", requires=["python-pptx"]),
            Capability("set_text", self.name, "Modify title/body text", requires=["python-pptx"]),
            Capability("add_image", self.name, "Add an image to a slide", requires=["python-pptx"]),
            Capability("add_shape", self.name, "Add a shape", requires=["python-pptx"]),
            Capability("add_table", self.name, "Add a table", requires=["python-pptx"]),
            Capability("add_chart", self.name, "Add a chart", requires=["python-pptx"]),
            Capability("theme", self.name, "Apply consistent title/body fonts", requires=["python-pptx"]),
        ]

    def _pptx(self):
        return require_module("pptx", extra="presentation", feature="Presentation editing")

    def inspect(self, path: Path) -> FileInfo:
        Presentation = self._pptx().Presentation
        prs = Presentation(str(path))
        slides = []
        for i, slide in enumerate(prs.slides):
            title = ""
            if slide.shapes.title:
                title = slide.shapes.title.text
            slides.append({"index": i, "title": title, "shapes": len(slide.shapes)})
        return FileInfo(
            path=str(path),
            exists=True,
            size_bytes=path.stat().st_size,
            mime_hint="application/vnd.openxmlformats-officedocument.presentationml.presentation",
            module=self.name,
            details={"slide_count": len(prs.slides), "slides": slides},
        )

    def edit(self, operation: str, paths: list[Path], options: EditOptions, **kwargs: Any) -> EditResult:
        op = operation.lower().replace("-", "_")
        handlers = {
            "create": self._create,
            "add_slide": self._add_slide,
            "remove_slide": self._remove_slide,
            "set_text": self._set_text,
            "add_image": self._add_image,
            "add_shape": self._add_shape,
            "add_table": self._add_table,
            "add_chart": self._add_chart,
            "theme": self._theme,
        }
        if op not in handlers:
            return EditResult(
                success=False,
                operation=operation,
                module=self.name,
                input_paths=[str(p) for p in paths],
                output_path=None,
                error=f"Unknown presentation operation: {operation}",
            )
        return handlers[op](paths, options, **kwargs)

    def _create(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        Presentation = self._pptx().Presentation
        out = options.output or (paths[0] if paths else Path("presentation.pptx"))
        if out.suffix.lower() != ".pptx":
            out = out.with_suffix(".pptx")
        if options.dry_run:
            return self.finish(
                operation="create",
                paths=paths or [out],
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("create", out),
            )
        prs = Presentation()
        title = str(kw.get("title", "ParamEdit Presentation"))
        subtitle = str(kw.get("subtitle", "Param Web Solutions"))
        slide = prs.slides.add_slide(prs.slide_layouts[0])
        slide.shapes.title.text = title
        if len(slide.placeholders) > 1:
            slide.placeholders[1].text = subtitle
        out.parent.mkdir(parents=True, exist_ok=True)
        prs.save(str(out))
        return self.finish(
            operation="create",
            paths=paths or [out],
            output=out,
            backup=None,
            options=options,
            message=f"Created presentation {out.name}",
        )

    def _add_slide(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        Presentation = self._pptx().Presentation
        out, backup = self.prepare_output(src, options, operation="add_slide")
        if options.dry_run:
            return self.finish(
                operation="add_slide",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("add_slide", out),
            )
        prs = Presentation(str(src))
        layout_idx = int(kw.get("layout", 1))
        layout = prs.slide_layouts[min(layout_idx, len(prs.slide_layouts) - 1)]
        slide = prs.slides.add_slide(layout)
        title = str(kw.get("title", "New Slide"))
        body = str(kw.get("body", kw.get("text", "")))
        if slide.shapes.title:
            slide.shapes.title.text = title
        for shape in slide.placeholders:
            if shape.placeholder_format.idx == 1 and body:
                shape.text = body
                break
        prs.save(str(out))
        return self.finish(
            operation="add_slide",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Added slide '{title}'",
        )

    def _remove_slide(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        index = int(kw.get("index", 0))
        Presentation = self._pptx().Presentation
        out, backup = self.prepare_output(src, options, operation="remove_slide")
        if options.dry_run:
            return self.finish(
                operation="remove_slide",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("remove_slide", out),
            )
        prs = Presentation(str(src))
        if index < 0 or index >= len(prs.slides):
            return self.finish(
                operation="remove_slide",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error="Slide index out of range",
            )
        slide_id = prs.slides._sldIdLst[index]  # noqa: SLF001 — python-pptx API
        prs.part.drop_rel(slide_id.rId)
        del prs.slides._sldIdLst[index]  # noqa: SLF001
        prs.save(str(out))
        return self.finish(
            operation="remove_slide",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Removed slide {index}",
        )

    def _set_text(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        index = int(kw.get("index", 0))
        Presentation = self._pptx().Presentation
        out, backup = self.prepare_output(src, options, operation="set_text")
        if options.dry_run:
            return self.finish(
                operation="set_text",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("set_text", out),
            )
        prs = Presentation(str(src))
        if index < 0 or index >= len(prs.slides):
            return self.finish(
                operation="set_text",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error="Slide index out of range",
            )
        slide = prs.slides[index]
        if kw.get("title") is not None and slide.shapes.title:
            slide.shapes.title.text = str(kw["title"])
        if kw.get("body") is not None:
            for shape in slide.placeholders:
                if shape.placeholder_format.idx == 1:
                    shape.text = str(kw["body"])
                    break
        prs.save(str(out))
        return self.finish(
            operation="set_text",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Updated slide {index} text",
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
        Presentation = self._pptx().Presentation
        Inches = require_module("pptx.util", extra="presentation", feature="Images").Inches
        out, backup = self.prepare_output(src, options, operation="add_image")
        index = int(kw.get("index", max(len(Presentation(str(src)).slides) - 1, 0)))
        if options.dry_run:
            return self.finish(
                operation="add_image",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("add_image", out),
            )
        prs = Presentation(str(src))
        slide = prs.slides[index]
        left = Inches(float(kw.get("left", 1)))
        top = Inches(float(kw.get("top", 2)))
        width = Inches(float(kw.get("width", 4)))
        slide.shapes.add_picture(str(image), left, top, width=width)
        prs.save(str(out))
        return self.finish(
            operation="add_image",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message="Image added to slide",
        )

    def _add_shape(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        Presentation = self._pptx().Presentation
        Inches = require_module("pptx.util", extra="presentation", feature="Shapes").Inches
        MSO_SHAPE = require_module(
            "pptx.enum.shapes", extra="presentation", feature="Shapes"
        ).MSO_SHAPE
        out, backup = self.prepare_output(src, options, operation="add_shape")
        index = int(kw.get("index", 0))
        if options.dry_run:
            return self.finish(
                operation="add_shape",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("add_shape", out),
            )
        prs = Presentation(str(src))
        slide = prs.slides[index]
        shape = slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE,
            Inches(float(kw.get("left", 1))),
            Inches(float(kw.get("top", 1))),
            Inches(float(kw.get("width", 2))),
            Inches(float(kw.get("height", 1))),
        )
        if kw.get("text"):
            shape.text = str(kw["text"])
        prs.save(str(out))
        return self.finish(
            operation="add_shape",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message="Shape added",
        )

    def _add_table(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        rows = int(kw.get("rows", 2))
        cols = int(kw.get("cols", 2))
        Presentation = self._pptx().Presentation
        Inches = require_module("pptx.util", extra="presentation", feature="Tables").Inches
        out, backup = self.prepare_output(src, options, operation="add_table")
        index = int(kw.get("index", 0))
        if options.dry_run:
            return self.finish(
                operation="add_table",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("add_table", out),
            )
        prs = Presentation(str(src))
        slide = prs.slides[index]
        table_shape = slide.shapes.add_table(
            rows,
            cols,
            Inches(1),
            Inches(2),
            Inches(6),
            Inches(1.5),
        )
        data = kw.get("data")
        if data:
            for r, row in enumerate(data[:rows]):
                for c, val in enumerate(row[:cols]):
                    table_shape.table.cell(r, c).text = str(val)
        prs.save(str(out))
        return self.finish(
            operation="add_table",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Added {rows}x{cols} table",
        )

    def _add_chart(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        Presentation = self._pptx().Presentation
        Inches = require_module("pptx.util", extra="presentation", feature="Charts").Inches
        ChartData = require_module("pptx.chart.data", extra="presentation", feature="Charts").ChartData
        XL_CHART_TYPE = require_module(
            "pptx.enum.chart", extra="presentation", feature="Charts"
        ).XL_CHART_TYPE
        out, backup = self.prepare_output(src, options, operation="add_chart")
        index = int(kw.get("index", 0))
        if options.dry_run:
            return self.finish(
                operation="add_chart",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("add_chart", out),
            )
        categories = kw.get("categories") or ["A", "B", "C"]
        series = kw.get("series") or {"Series 1": [1, 2, 3]}
        chart_data = ChartData()
        chart_data.categories = categories
        for name, values in series.items():
            chart_data.add_series(str(name), tuple(values))
        prs = Presentation(str(src))
        slide = prs.slides[index]
        slide.shapes.add_chart(
            XL_CHART_TYPE.COLUMN_CLUSTERED,
            Inches(1),
            Inches(2),
            Inches(6),
            Inches(4),
            chart_data,
        )
        prs.save(str(out))
        return self.finish(
            operation="add_chart",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message="Chart added",
        )

    def _theme(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        Presentation = self._pptx().Presentation
        Pt = require_module("pptx.util", extra="presentation", feature="Theme").Pt
        out, backup = self.prepare_output(src, options, operation="theme")
        title_size = int(kw.get("title_size", 32))
        body_size = int(kw.get("body_size", 18))
        if options.dry_run:
            return self.finish(
                operation="theme",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("theme", out),
            )
        prs = Presentation(str(src))
        for slide in prs.slides:
            for shape in slide.shapes:
                if not shape.has_text_frame:
                    continue
                for para in shape.text_frame.paragraphs:
                    for run in para.runs:
                        if shape == slide.shapes.title:
                            run.font.size = Pt(title_size)
                            run.font.bold = True
                        else:
                            run.font.size = Pt(body_size)
        prs.save(str(out))
        return self.finish(
            operation="theme",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message="Theme fonts applied",
        )
