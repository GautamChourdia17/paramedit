"""Editing modules — lazy-loaded by the engine."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from paramedit.modules.base import EditModule

MODULE_LOADERS = {
    "image": "paramedit.modules.image:ImageModule",
    "video": "paramedit.modules.video:VideoModule",
    "audio": "paramedit.modules.audio:AudioModule",
    "document": "paramedit.modules.document:DocumentModule",
    "pdf": "paramedit.modules.pdf:PdfModule",
    "spreadsheet": "paramedit.modules.spreadsheet:SpreadsheetModule",
    "presentation": "paramedit.modules.presentation:PresentationModule",
    "code": "paramedit.modules.code:CodeModule",
}


def load_module(name: str) -> EditModule:
    if name not in MODULE_LOADERS:
        raise KeyError(f"Unknown module: {name}")
    import importlib

    path, cls_name = MODULE_LOADERS[name].split(":")
    mod = importlib.import_module(path)
    return getattr(mod, cls_name)()


__all__ = ["MODULE_LOADERS", "load_module"]
