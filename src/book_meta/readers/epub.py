"""EPUB: заглушка tracer bullet. TODO: DOM -> блоки, MathML/TeX-аннотации, assets из zip."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image

from book_meta.ir import BookIR
from book_meta.models.location import Rect

_MSG = "EPUB пока не реализован"  # TODO: Вообще всё вот это


class EpubSource:
    """Заглушка EPUB-источника: методы пока только сообщают, что формат не реализован."""

    format = "epub"

    def __init__(self, path: str | Path, **_: Any) -> None:
        self.path = Path(path)

    def read_ir(self) -> BookIR:
        """TODO: разобрать DOM EPUB в блоки, MathML/TeX-аннотации и оглавление."""
        raise NotImplementedError(_MSG)

    def render(self, page: int, bbox: Rect, dpi: int) -> Image.Image:
        """Для EPUB рендер страниц не нужен; заглушка."""
        raise NotImplementedError(_MSG)

    def asset(self, ref: str) -> bytes:
        """TODO: отдать файл из zip-контейнера EPUB по ссылке."""
        raise NotImplementedError(_MSG)
