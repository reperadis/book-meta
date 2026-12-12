"""DjVu: заглушка tracer bullet. TODO: скрытый текстовый слой + outline; без текста - layout/OCR по рендеру страницы."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image

from book_meta.ir import BookIR
from book_meta.models.location import Rect

_MSG = "DjVu пока не реализован" # TODO: Вот это всё


class DjvuSource:
    """Заглушка `BookSource` для DjVu (architecture §4.1).

    В будущем: скрытый текстовый слой + outline -> `BookIR`; без текста это скан, дальше layout/OCR
    по рендеру страницы. `asset` отдаёт страницу или вложенное изображение.
    """
    format = "djvu"

    def __init__(self, path: str | Path, **_: Any) -> None:
        """Запомнить путь; остальные аргументы (`layout`, `renderer`, `pages`) пока игнорируются."""
        self.path = Path(path)

    def read_ir(self) -> BookIR:
        """Прочитать DjVu в `BookIR` — пока не реализовано."""
        raise NotImplementedError(_MSG)

    def render(self, page: int, bbox: Rect, dpi: int) -> Image.Image:
        """Отрендерить часть растровой страницы DjVu — пока не реализовано."""
        raise NotImplementedError(_MSG)

    def asset(self, ref: str) -> bytes:
        """Отдать страницу или вложенное изображение DjVu — пока не реализовано."""
        raise NotImplementedError(_MSG)
