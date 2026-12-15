"""PDF editing via PyMuPDF and pypdf."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from paramedit.modules.base import EditModule
from paramedit.types import Capability, EditOptions, EditResult, FileInfo
from paramedit.utils.deps import require_module


class PdfModule(EditModule):
    name = "pdf"

    def capabilities(self) -> list[Capability]:
        return [
            Capability("merge", self.name, "Merge PDF files", requires=["PyMuPDF|pypdf"]),
            Capability("split", self.name, "Split PDF into single-page files", requires=["PyMuPDF"]),
            Capability("extract_pages", self.name, "Extract page ranges", requires=["PyMuPDF"]),
            Capability("rearrange", self.name, "Reorder pages", requires=["PyMuPDF"]),
            Capability("rotate", self.name, "Rotate pages", requires=["PyMuPDF"]),
            Capability("watermark", self.name, "Add text watermark", requires=["PyMuPDF"]),
            Capability("annotate", self.name, "Add a text annotation", requires=["PyMuPDF"]),
            Capability("extract_text", self.name, "Extract text to a file", requires=["PyMuPDF"]),
            Capability("extract_images", self.name, "Extract embedded images", requires=["PyMuPDF"]),
            Capability("fill_form", self.name, "Fill AcroForm fields where supported", requires=["pypdf"]),
            Capability("compress", self.name, "Compress PDF images/content", requires=["PyMuPDF"]),
        ]

    def _fitz(self):
        return require_module("fitz", extra="pdf", feature="PDF editing")

    def inspect(self, path: Path) -> FileInfo:
        fitz = self._fitz()
        doc = fitz.open(str(path))
        try:
            details = {
                "pages": doc.page_count,
                "metadata": dict(doc.metadata or {}),
                "is_encrypted": doc.is_encrypted,
                "is_form": bool(doc.is_form_pdf) if hasattr(doc, "is_form_pdf") else False,
            }
        finally:
            doc.close()
        return FileInfo(
            path=str(path),
            exists=True,
            size_bytes=path.stat().st_size,
            mime_hint="application/pdf",
            module=self.name,
            details=details,
        )

    def edit(self, operation: str, paths: list[Path], options: EditOptions, **kwargs: Any) -> EditResult:
        op = operation.lower().replace("-", "_")
        handlers = {
            "merge": self._merge,
            "split": self._split,
            "extract_pages": self._extract_pages,
            "rearrange": self._rearrange,
            "rotate": self._rotate,
            "watermark": self._watermark,
            "annotate": self._annotate,
            "extract_text": self._extract_text,
            "extract_images": self._extract_images,
            "fill_form": self._fill_form,
            "compress": self._compress,
        }
        if op not in handlers:
            return EditResult(
                success=False,
                operation=operation,
                module=self.name,
                input_paths=[str(p) for p in paths],
                output_path=None,
                error=f"Unknown PDF operation: {operation}",
            )
        return handlers[op](paths, options, **kwargs)

    def _merge(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        if len(paths) < 2:
            return self.finish(
                operation="merge",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error="merge requires at least two PDFs",
            )
        fitz = self._fitz()
        out = options.output or paths[0].with_name(f"{paths[0].stem}_merged.pdf")
        if options.dry_run:
            return self.finish(
                operation="merge",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("merge", out),
            )
        merged = fitz.open()
        try:
            for p in paths:
                with fitz.open(str(p)) as src:
                    merged.insert_pdf(src)
            out.parent.mkdir(parents=True, exist_ok=True)
            merged.save(str(out))
        finally:
            merged.close()
        return self.finish(
            operation="merge",
            paths=paths,
            output=out,
            backup=None,
            options=options,
            message=f"Merged {len(paths)} PDFs",
        )

    def _split(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        fitz = self._fitz()
        out_dir = options.output or src.with_name(f"{src.stem}_pages")
        if options.dry_run:
            return self.finish(
                operation="split",
                paths=paths,
                output=out_dir,
                backup=None,
                options=options,
                message=self.dry_message("split", out_dir),
            )
        out_dir.mkdir(parents=True, exist_ok=True)
        written: list[str] = []
        with fitz.open(str(src)) as doc:
            for i in range(doc.page_count):
                single = fitz.open()
                single.insert_pdf(doc, from_page=i, to_page=i)
                dest = out_dir / f"page_{i + 1:04d}.pdf"
                single.save(str(dest))
                single.close()
                written.append(str(dest))
        return self.finish(
            operation="split",
            paths=paths,
            output=out_dir,
            backup=None,
            options=options,
            message=f"Split into {len(written)} pages",
            details={"files": written},
        )

    def _extract_pages(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        pages = kw.get("pages")  # 1-based list or "1-3,5"
        if pages is None:
            return self.finish(
                operation="extract_pages",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error="Provide --pages e.g. 1-3,5",
            )
        indices = self._parse_pages(pages)
        fitz = self._fitz()
        out, backup = self.prepare_output(src, options, tag="extract", operation="extract_pages")
        if options.dry_run:
            return self.finish(
                operation="extract_pages",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("extract_pages", out),
                details={"pages": indices},
            )
        with fitz.open(str(src)) as doc:
            new = fitz.open()
            for i in indices:
                if 0 <= i < doc.page_count:
                    new.insert_pdf(doc, from_page=i, to_page=i)
            new.save(str(out))
            new.close()
        return self.finish(
            operation="extract_pages",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Extracted {len(indices)} page(s)",
            details={"pages": [i + 1 for i in indices]},
        )

    def _rearrange(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        order = kw.get("order") or kw.get("pages")
        if not order:
            return self.finish(
                operation="rearrange",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error="Provide --order e.g. 3,1,2",
            )
        indices = self._parse_pages(order)
        fitz = self._fitz()
        out, backup = self.prepare_output(src, options, tag="rearranged", operation="rearrange")
        if options.dry_run:
            return self.finish(
                operation="rearrange",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("rearrange", out),
            )
        with fitz.open(str(src)) as doc:
            new = fitz.open()
            for i in indices:
                if 0 <= i < doc.page_count:
                    new.insert_pdf(doc, from_page=i, to_page=i)
            new.save(str(out))
            new.close()
        return self.finish(
            operation="rearrange",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message="Pages rearranged",
            details={"order": [i + 1 for i in indices]},
        )

    def _rotate(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        degrees = int(kw.get("degrees", kw.get("angle", 90)))
        fitz = self._fitz()
        out, backup = self.prepare_output(src, options, tag="rotated", operation="rotate")
        if options.dry_run:
            return self.finish(
                operation="rotate",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("rotate", out),
            )
        with fitz.open(str(src)) as doc:
            for page in doc:
                page.set_rotation((page.rotation + degrees) % 360)
            doc.save(str(out))
        return self.finish(
            operation="rotate",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Rotated pages by {degrees}°",
        )

    def _watermark(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        text = str(kw.get("text", "ParamEdit"))
        fitz = self._fitz()
        out, backup = self.prepare_output(src, options, tag="watermark", operation="watermark")
        if options.dry_run:
            return self.finish(
                operation="watermark",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("watermark", out),
            )
        with fitz.open(str(src)) as doc:
            for page in doc:
                rect = page.rect
                # insert_textbox accepts morph/rotation more reliably than insert_text.
                page.insert_textbox(
                    rect,
                    text,
                    fontsize=48,
                    color=(0.7, 0.7, 0.7),
                    align=1,  # center
                    overlay=True,
                )
            doc.save(str(out))
        return self.finish(
            operation="watermark",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Watermarked with '{text}'",
        )

    def _annotate(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        text = str(kw.get("text", "Note"))
        page_no = int(kw.get("page", 1)) - 1
        fitz = self._fitz()
        out, backup = self.prepare_output(src, options, tag="annotated", operation="annotate")
        if options.dry_run:
            return self.finish(
                operation="annotate",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("annotate", out),
            )
        with fitz.open(str(src)) as doc:
            if page_no < 0 or page_no >= doc.page_count:
                return self.finish(
                    operation="annotate",
                    paths=paths,
                    output=None,
                    backup=None,
                    options=options,
                    success=False,
                    error="Page out of range",
                )
            page = doc[page_no]
            annot = page.add_text_annot((50, 50), text)
            annot.update()
            doc.save(str(out))
        return self.finish(
            operation="annotate",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message="Annotation added",
        )

    def _extract_text(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        fitz = self._fitz()
        out, backup = self.prepare_output(
            src, options, suffix=".txt", tag="text", operation="extract_text"
        )
        if options.dry_run:
            return self.finish(
                operation="extract_text",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("extract_text", out),
            )
        with fitz.open(str(src)) as doc:
            chunks = [page.get_text() for page in doc]
        out.write_text("\n".join(chunks), encoding="utf-8")
        return self.finish(
            operation="extract_text",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message="Text extracted",
            details={"chars": sum(len(c) for c in chunks)},
        )

    def _extract_images(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        fitz = self._fitz()
        out_dir = options.output or src.with_name(f"{src.stem}_images")
        if options.dry_run:
            return self.finish(
                operation="extract_images",
                paths=paths,
                output=out_dir,
                backup=None,
                options=options,
                message=self.dry_message("extract_images", out_dir),
            )
        out_dir.mkdir(parents=True, exist_ok=True)
        saved: list[str] = []
        with fitz.open(str(src)) as doc:
            for page_index, page in enumerate(doc):
                for img_index, img in enumerate(page.get_images(full=True)):
                    xref = img[0]
                    pix = fitz.Pixmap(doc, xref)
                    if pix.n > 4:
                        pix = fitz.Pixmap(fitz.csRGB, pix)
                    dest = out_dir / f"p{page_index + 1}_{img_index + 1}.png"
                    pix.save(str(dest))
                    saved.append(str(dest))
        return self.finish(
            operation="extract_images",
            paths=paths,
            output=out_dir,
            backup=None,
            options=options,
            message=f"Extracted {len(saved)} image(s)",
            details={"files": saved},
        )

    def _fill_form(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        fields = kw.get("fields") or {}
        if not fields:
            return self.finish(
                operation="fill_form",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error="Provide fields dict via --fields JSON",
            )
        PdfReader = require_module("pypdf", extra="pdf", feature="PDF forms").PdfReader
        PdfWriter = require_module("pypdf", extra="pdf", feature="PDF forms").PdfWriter
        out, backup = self.prepare_output(src, options, tag="filled", operation="fill_form")
        if options.dry_run:
            return self.finish(
                operation="fill_form",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("fill_form", out),
            )
        reader = PdfReader(str(src))
        writer = PdfWriter()
        writer.append(reader)
        writer.update_page_form_field_values(writer.pages[0], fields)
        with open(out, "wb") as fh:
            writer.write(fh)
        return self.finish(
            operation="fill_form",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Filled {len(fields)} field(s)",
            details={"fields": list(fields.keys())},
        )

    def _compress(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        fitz = self._fitz()
        out, backup = self.prepare_output(src, options, tag="compressed", operation="compress")
        if options.dry_run:
            return self.finish(
                operation="compress",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("compress", out),
            )
        with fitz.open(str(src)) as doc:
            doc.save(
                str(out),
                garbage=4,
                deflate=True,
                clean=True,
            )
        return self.finish(
            operation="compress",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message="PDF compressed",
            details={
                "input_bytes": src.stat().st_size,
                "output_bytes": out.stat().st_size,
            },
        )

    @staticmethod
    def _parse_pages(spec: Any) -> list[int]:
        """Parse 1-based page specs into 0-based indices."""
        if isinstance(spec, list):
            return [int(x) - 1 for x in spec]
        indices: list[int] = []
        for part in str(spec).split(","):
            part = part.strip()
            if not part:
                continue
            if "-" in part:
                a, b = part.split("-", 1)
                indices.extend(range(int(a) - 1, int(b)))
            else:
                indices.append(int(part) - 1)
        return indices
