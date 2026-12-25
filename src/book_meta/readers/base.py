"""Контракт чтения книги: любой формат сводится к `BookIR`. Reader не знает, что такое LaTeX."""
from __future__ import annotations

from typing import Protocol

from PIL import Image

from book_meta.ir import BookIR
from book_meta.models.location import Rect


class BookSource(Protocol):
    """Контракт книги одного формата: чтение в `BookIR`, рендер области и доступ к ассетам."""

    format: str

    def read_ir(self) -> BookIR:
        """Читает файл и строит независимое от формата представление `BookIR`."""
        ...

    def render(self, page: int, bbox: Rect, dpi: int) -> Image.Image:
        """Рендерит область `bbox` страницы `page` в dpi (нужно PDF и DjVu)."""
        ...  # PDF / DjVu

    def asset(self, ref: str) -> bytes:
        """Возвращает байты вложенного ресурса по ссылке (assets EPUB / DjVu)."""
        ...  # assets EPUB / DjVu
