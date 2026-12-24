"""DjVu: заглушка tracer bullet. TODO: скрытый текстовый слой + outline; без текста - layout/OCR по рендеру страницы."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image

from book_meta.ir import BookIR
from book_meta.models.location import Rect

_MSG = "DjVu пока не реализован"  # TODO: Вот это всё


class DjvuSource:
    """Заглушка DjVu-источника: методы пока только сообщают, что формат не реализован."""

    format = "djvu"

    def __init__(self, path: str | Path, **_: Any) -> None:
        self.path = Path(path)

    def read_ir(self) -> BookIR:
        """TODO: скрытый текстовый слой и outline; при их отсутствии — layout/OCR по рендеру."""
        raise NotImplementedError(_MSG)

    def render(self, page: int, bbox: Rect, dpi: int) -> Image.Image:
        """TODO: растеризовать страницу DjVu и вырезать bbox."""
        raise NotImplementedError(_MSG)

    def asset(self, ref: str) -> bytes:
        """TODO: вернуть страницу или вложенное изображение DjVu."""
        raise NotImplementedError(_MSG)
