"""EPUB: заглушка tracer bullet. TODO: DOM -> блоки, MathML/TeX-аннотации, assets из zip."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image

from book_meta.ir import BookIR
from book_meta.models.location import Rect

_MSG = "EPUB пока не реализован" # TODO: Вообще всё вот это


class EpubSource:
    """Заглушка `BookSource` для EPUB (architecture §4.1).

    В будущем: DOM -> блоки, MathML/TeX-аннотации в `raw`, assets из zip; `render` для EPUB не нужен.
    """
    format = "epub"

    def __init__(self, path: str | Path, **_: Any) -> None:
        """Запомнить путь; остальные аргументы (`layout`, `renderer`, `pages`) EPUB не использует."""
        self.path = Path(path)

    def read_ir(self) -> BookIR:
        """Прочитать EPUB в `BookIR` — пока не реализовано."""
        raise NotImplementedError(_MSG)

    def render(self, page: int, bbox: Rect, dpi: int) -> Image.Image:
        """Для EPUB не нужен: страниц как в PDF нет — пока не реализовано."""
        raise NotImplementedError(_MSG)

    def asset(self, ref: str) -> bytes:
        """Отдать файл из zip EPUB (изображение, SVG) — пока не реализовано."""
        raise NotImplementedError(_MSG)
