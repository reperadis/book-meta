"""EPUB: заглушка tracer bullet. TODO: DOM -> блоки, MathML/TeX-аннотации, assets из zip."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image

from book_meta.ir import BookIR
from book_meta.models.location import Rect
from book_meta.readers.base import SourceBase, SourceCapabilities

_MSG = "EPUB пока не реализован"  # TODO: DOM track (P3)


class EpubSource(SourceBase):
    """Заглушка `BookSource` для EPUB: DOM/assets capabilities без page renderer."""

    format = "epub"
    capabilities = SourceCapabilities(dom=True, assets=True, native_mathml=True)

    def __init__(self, path: str | Path, **_: Any) -> None:
        """Запомнить путь; остальные аргументы EPUB не использует."""
        self.path = Path(path)

    def read_ir(self) -> BookIR:
        """Прочитать EPUB в `BookIR` — пока не реализовано."""
        raise NotImplementedError(_MSG)

    def render_page(self, page_index: int, dpi: int) -> Image.Image:
        """Для reflowable EPUB страниц как в PDF нет; capability render=False."""
        raise NotImplementedError(_MSG)

    def render(self, page: int, bbox: Rect, dpi: int) -> Image.Image:
        """Для EPUB не нужен: страниц как в PDF нет — пока не реализовано."""
        raise NotImplementedError(_MSG)

    def asset(self, ref: str) -> bytes:
        """Отдать файл из zip EPUB (изображение, SVG) — пока не реализовано."""
        raise NotImplementedError(_MSG)
