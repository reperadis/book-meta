"""DjVu: заглушка tracer bullet. TODO: скрытый текстовый слой + outline; без текста - layout/OCR."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image

from book_meta.ir import BookIR
from book_meta.models.location import Rect
from book_meta.readers.base import SourceBase, SourceCapabilities

_MSG = "DjVu пока не реализован"  # TODO: P5


class DjvuSource(SourceBase):
    """Заглушка `BookSource` для DjVu (paged track, P5)."""

    format = "djvu"
    capabilities = SourceCapabilities(paged=True, render=True, text_layer=True, outline=True)

    def __init__(self, path: str | Path, **_: Any) -> None:
        """Запомнить путь; остальные аргументы пока игнорируются."""
        self.path = Path(path)

    def read_ir(self) -> BookIR:
        """Прочитать DjVu в `BookIR` — пока не реализовано."""
        raise NotImplementedError(_MSG)

    def render_page(self, page_index: int, dpi: int) -> Image.Image:
        """Отрендерить страницу DjVu — пока не реализовано."""
        raise NotImplementedError(_MSG)

    def render(self, page: int, bbox: Rect, dpi: int) -> Image.Image:
        """Отрендерить часть растровой страницы DjVu — пока не реализовано."""
        raise NotImplementedError(_MSG)

    def asset(self, ref: str) -> bytes:
        """Отдать страницу или вложенное изображение DjVu — пока не реализовано."""
        raise NotImplementedError(_MSG)
