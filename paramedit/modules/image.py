"""Image editing via Pillow (+ optional OpenCV / rembg)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from paramedit.modules.base import EditModule
from paramedit.types import Capability, EditOptions, EditResult, FileInfo
from paramedit.utils.deps import require_module


class ImageModule(EditModule):
    name = "image"

    def capabilities(self) -> list[Capability]:
        return [
            Capability("resize", self.name, "Resize image to width/height"),
            Capability("crop", self.name, "Crop image to a box"),
            Capability("rotate", self.name, "Rotate image by degrees"),
            Capability("compress", self.name, "Compress / re-encode image"),
            Capability("adjust", self.name, "Brightness, contrast, saturation, sharpness"),
            Capability("convert", self.name, "Convert image format"),
            Capability("watermark", self.name, "Add text watermark"),
            Capability("overlay", self.name, "Overlay one image onto another"),
            Capability("combine", self.name, "Combine images horizontally or vertically"),
            Capability("filter", self.name, "Apply blur/sharpen/grayscale/edge filters"),
            Capability(
                "remove_bg",
                self.name,
                "Remove background (optional rembg)",
                status="experimental",
                requires=["rembg"],
            ),
            Capability("transparent_png", self.name, "Export as transparent PNG"),
        ]

    def _pil(self):
        return require_module("PIL.Image", extra="image", feature="Image editing")

    def _image_ops(self):
        ImageEnhance = require_module("PIL.ImageEnhance", extra="image", feature="Image adjust")
        ImageFilter = require_module("PIL.ImageFilter", extra="image", feature="Image filters")
        ImageDraw = require_module("PIL.ImageDraw", extra="image", feature="Image drawing")
        ImageFont = require_module("PIL.ImageFont", extra="image", feature="Image fonts")
        return ImageEnhance, ImageFilter, ImageDraw, ImageFont

    def inspect(self, path: Path) -> FileInfo:
        Image = self._pil()
        with Image.open(path) as im:
            details = {
                "format": im.format,
                "mode": im.mode,
                "width": im.width,
                "height": im.height,
                "has_transparency": im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info,
            }
        return FileInfo(
            path=str(path),
            exists=True,
            size_bytes=path.stat().st_size,
            mime_hint=f"image/{(path.suffix.lstrip('.') or 'unknown').lower()}",
            module=self.name,
            details=details,
        )

    def edit(self, operation: str, paths: list[Path], options: EditOptions, **kwargs: Any) -> EditResult:
        op = operation.lower().replace("-", "_")
        handlers = {
            "resize": self._resize,
            "crop": self._crop,
            "rotate": self._rotate,
            "compress": self._compress,
            "adjust": self._adjust,
            "convert": self._convert,
            "watermark": self._watermark,
            "overlay": self._overlay,
            "combine": self._combine,
            "filter": self._filter,
            "remove_bg": self._remove_bg,
            "transparent_png": self._transparent_png,
        }
        if op not in handlers:
            return EditResult(
                success=False,
                operation=operation,
                module=self.name,
                input_paths=[str(p) for p in paths],
                output_path=None,
                error=f"Unknown image operation: {operation}",
            )
        return handlers[op](paths, options, **kwargs)

    def _open(self, path: Path):
        Image = self._pil()
        return Image.open(path)

    def _save(self, im, out: Path, **save_kwargs: Any) -> None:
        out.parent.mkdir(parents=True, exist_ok=True)
        fmt = save_kwargs.pop("format", None)
        if fmt:
            fmt = str(fmt).upper()
            aliases = {"JPG": "JPEG", "TIF": "TIFF"}
            fmt = aliases.get(fmt, fmt)
        elif out.suffix.lower() == ".png":
            fmt = "PNG"
        elif out.suffix.lower() in {".jpg", ".jpeg"}:
            fmt = "JPEG"
        elif out.suffix.lower() == ".webp":
            fmt = "WEBP"
        if fmt == "JPEG" and im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGB")
        if fmt == "JPEG" and "quality" not in save_kwargs:
            save_kwargs["quality"] = 85
            save_kwargs.setdefault("optimize", True)
        im.save(out, format=fmt, **save_kwargs)

    def _resize(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        width = kw.get("width")
        height = kw.get("height")
        if not width and not height:
            return self.finish(
                operation="resize",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error="Provide --width and/or --height",
            )
        Image = self._pil()
        with self._open(src) as im:
            w, h = im.size
            if width and height:
                size = (int(width), int(height))
            elif width:
                size = (int(width), int(h * int(width) / w))
            else:
                size = (int(w * int(height) / h), int(height))
            out, backup = self.prepare_output(src, options, operation="resize")
            if options.dry_run:
                return self.finish(
                    operation="resize",
                    paths=paths,
                    output=out,
                    backup=None,
                    options=options,
                    message=self.dry_message("resize", out),
                    details={"size": size},
                )
            resized = im.resize(size, Image.Resampling.LANCZOS)
            self._save(resized, out)
        return self.finish(
            operation="resize",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Resized to {size[0]}x{size[1]}",
            details={"size": size},
        )

    def _crop(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        box = kw.get("box")
        if not box or len(box) != 4:
            left = int(kw.get("left", 0))
            top = int(kw.get("top", 0))
            right = int(kw.get("right", 0))
            bottom = int(kw.get("bottom", 0))
            if not (right and bottom):
                return self.finish(
                    operation="crop",
                    paths=paths,
                    output=None,
                    backup=None,
                    options=options,
                    success=False,
                    error="Provide box=(l,t,r,b) or --left/--top/--right/--bottom",
                )
            box = (left, top, right, bottom)
        out, backup = self.prepare_output(src, options, operation="crop")
        if options.dry_run:
            return self.finish(
                operation="crop",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("crop", out),
                details={"box": list(box)},
            )
        with self._open(src) as im:
            cropped = im.crop(tuple(int(x) for x in box))
            self._save(cropped, out)
        return self.finish(
            operation="crop",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Cropped to {box}",
            details={"box": list(box)},
        )

    def _rotate(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        degrees = float(kw.get("degrees", kw.get("angle", 90)))
        expand = bool(kw.get("expand", True))
        out, backup = self.prepare_output(src, options, operation="rotate")
        if options.dry_run:
            return self.finish(
                operation="rotate",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("rotate", out),
                details={"degrees": degrees},
            )
        Image = self._pil()
        with self._open(src) as im:
            rotated = im.rotate(-degrees, expand=expand, resample=Image.Resampling.BICUBIC)
            self._save(rotated, out)
        return self.finish(
            operation="rotate",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Rotated {degrees}°",
            details={"degrees": degrees},
        )

    def _compress(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        quality = int(kw.get("quality", 75))
        out, backup = self.prepare_output(
            src,
            options,
            suffix=src.suffix if src.suffix.lower() in {".jpg", ".jpeg", ".webp"} else ".jpg",
            operation="compress",
        )
        if options.dry_run:
            return self.finish(
                operation="compress",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("compress", out),
                details={"quality": quality},
            )
        with self._open(src) as im:
            self._save(im, out, quality=quality, optimize=True)
        return self.finish(
            operation="compress",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Compressed with quality={quality}",
            details={"quality": quality, "size_bytes": out.stat().st_size},
        )

    def _adjust(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        ImageEnhance, _, _, _ = self._image_ops()
        out, backup = self.prepare_output(src, options, operation="adjust")
        factors = {
            "brightness": float(kw.get("brightness", 1.0)),
            "contrast": float(kw.get("contrast", 1.0)),
            "saturation": float(kw.get("saturation", 1.0)),
            "sharpness": float(kw.get("sharpness", 1.0)),
        }
        if options.dry_run:
            return self.finish(
                operation="adjust",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("adjust", out),
                details=factors,
            )
        with self._open(src) as im:
            img = im.convert("RGB") if im.mode not in ("RGB", "RGBA") else im.copy()
            if factors["brightness"] != 1.0:
                img = ImageEnhance.Brightness(img).enhance(factors["brightness"])
            if factors["contrast"] != 1.0:
                img = ImageEnhance.Contrast(img).enhance(factors["contrast"])
            if factors["saturation"] != 1.0:
                img = ImageEnhance.Color(img).enhance(factors["saturation"])
            if factors["sharpness"] != 1.0:
                img = ImageEnhance.Sharpness(img).enhance(factors["sharpness"])
            self._save(img, out)
        return self.finish(
            operation="adjust",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message="Adjusted image",
            details=factors,
        )

    def _convert(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        fmt = str(kw.get("format", "png")).lower().lstrip(".")
        suffix = f".{fmt}"
        out, backup = self.prepare_output(src, options, suffix=suffix, tag="converted", operation="convert")
        if options.dry_run:
            return self.finish(
                operation="convert",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("convert", out),
                details={"format": fmt},
            )
        with self._open(src) as im:
            self._save(im, out, format=fmt.upper())
        return self.finish(
            operation="convert",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Converted to {fmt}",
            details={"format": fmt},
        )

    def _watermark(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        text = str(kw.get("text", "ParamEdit"))
        _, _, ImageDraw, ImageFont = self._image_ops()
        out, backup = self.prepare_output(src, options, operation="watermark")
        if options.dry_run:
            return self.finish(
                operation="watermark",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("watermark", out),
                details={"text": text},
            )
        with self._open(src) as im:
            img = im.convert("RGBA")
            overlay = img.copy()
            draw = ImageDraw.Draw(overlay)
            try:
                font = ImageFont.truetype("Arial.ttf", int(kw.get("size", 36)))
            except OSError:
                font = ImageFont.load_default()
            margin = 20
            bbox = draw.textbbox((0, 0), text, font=font)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            pos = (img.width - tw - margin, img.height - th - margin)
            draw.text(pos, text, fill=(255, 255, 255, 160), font=font)
            result = img.copy()
            result.alpha_composite(overlay)
            if out.suffix.lower() in {".jpg", ".jpeg"}:
                result = result.convert("RGB")
            self._save(result, out)
        return self.finish(
            operation="watermark",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Watermarked with '{text}'",
            details={"text": text},
        )

    def _overlay(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        if len(paths) < 2:
            return self.finish(
                operation="overlay",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error="overlay requires base and overlay image paths",
            )
        base_p, over_p = paths[0], paths[1]
        x, y = int(kw.get("x", 0)), int(kw.get("y", 0))
        out, backup = self.prepare_output(base_p, options, operation="overlay")
        if options.dry_run:
            return self.finish(
                operation="overlay",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("overlay", out),
            )
        with self._open(base_p) as base, self._open(over_p) as over:
            canvas = base.convert("RGBA")
            layer = over.convert("RGBA")
            canvas.alpha_composite(layer, dest=(x, y))
            self._save(canvas, out)
        return self.finish(
            operation="overlay",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message="Overlay applied",
            details={"x": x, "y": y},
        )

    def _combine(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        if len(paths) < 2:
            return self.finish(
                operation="combine",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error="combine requires at least two images",
            )
        Image = self._pil()
        direction = str(kw.get("direction", "horizontal")).lower()
        images = [self._open(p).convert("RGBA") for p in paths]
        try:
            if direction == "vertical":
                width = max(im.width for im in images)
                height = sum(im.height for im in images)
                canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
                y = 0
                for im in images:
                    canvas.paste(im, (0, y))
                    y += im.height
            else:
                width = sum(im.width for im in images)
                height = max(im.height for im in images)
                canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
                x = 0
                for im in images:
                    canvas.paste(im, (x, 0))
                    x += im.width
            out, backup = self.prepare_output(
                paths[0], options, suffix=".png", tag="combined", operation="combine"
            )
            if options.dry_run:
                return self.finish(
                    operation="combine",
                    paths=paths,
                    output=out,
                    backup=None,
                    options=options,
                    message=self.dry_message("combine", out),
                )
            self._save(canvas, out)
        finally:
            for im in images:
                im.close()
        return self.finish(
            operation="combine",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Combined {len(paths)} images ({direction})",
            details={"direction": direction, "count": len(paths)},
        )

    def _filter(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        kind = str(kw.get("filter", kw.get("name", "grayscale"))).lower()
        _, ImageFilter, _, _ = self._image_ops()
        out, backup = self.prepare_output(src, options, operation="filter")
        if options.dry_run:
            return self.finish(
                operation="filter",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("filter", out),
                details={"filter": kind},
            )
        with self._open(src) as im:
            if kind in ("gray", "grayscale"):
                result = im.convert("L").convert("RGB")
            elif kind == "blur":
                result = im.filter(ImageFilter.GaussianBlur(radius=float(kw.get("radius", 2))))
            elif kind == "sharpen":
                result = im.filter(ImageFilter.SHARPEN)
            elif kind in ("edge", "edges"):
                result = im.convert("L").filter(ImageFilter.FIND_EDGES).convert("RGB")
            elif kind == "contour":
                result = im.filter(ImageFilter.CONTOUR)
            else:
                return self.finish(
                    operation="filter",
                    paths=paths,
                    output=None,
                    backup=None,
                    options=options,
                    success=False,
                    error=f"Unknown filter: {kind}",
                )
            self._save(result, out)
        return self.finish(
            operation="filter",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message=f"Applied filter '{kind}'",
            details={"filter": kind},
        )

    def _remove_bg(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        try:
            rembg = require_module("rembg", extra="image-ai", feature="Background removal")
        except ImportError as exc:
            return self.finish(
                operation="remove_bg",
                paths=paths,
                output=None,
                backup=None,
                options=options,
                success=False,
                error=str(exc),
            )
        out, backup = self.prepare_output(
            src, options, suffix=".png", tag="nobg", operation="remove_bg"
        )
        if options.dry_run:
            return self.finish(
                operation="remove_bg",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("remove_bg", out),
            )
        data = src.read_bytes()
        result = rembg.remove(data)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(result)
        return self.finish(
            operation="remove_bg",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message="Background removed",
            details={"bytes": len(result)},
        )

    def _transparent_png(self, paths: list[Path], options: EditOptions, **kw: Any) -> EditResult:
        src = paths[0]
        out, backup = self.prepare_output(
            src, options, suffix=".png", tag="transparent", operation="transparent_png"
        )
        if options.dry_run:
            return self.finish(
                operation="transparent_png",
                paths=paths,
                output=out,
                backup=None,
                options=options,
                message=self.dry_message("transparent_png", out),
            )
        with self._open(src) as im:
            self._save(im.convert("RGBA"), out, format="PNG")
        return self.finish(
            operation="transparent_png",
            paths=paths,
            output=out,
            backup=backup,
            options=options,
            message="Exported transparent PNG",
        )
