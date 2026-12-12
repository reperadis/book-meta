"""Контракт чтения книги: любой формат сводится к `BookIR`. Reader не знает, что такое LaTeX."""
from __future__ import annotations

from typing import Protocol

from PIL import Image

from book_meta.ir import BookIR
from book_meta.models.location import Rect


class BookSource(Protocol):
    """Контракт источника книги, который видят pipeline и extractors (architecture §6).

    `read_ir` — стадия read; `render` и `asset` дают extractors доступ к evidence (кроп страницы,
    байты ассета), чтобы они не зависели от пути к файлу и формата.
    """
    format: str

    def read_ir(self) -> BookIR:
        """Прочитать файл в `BookIR`: блоки, порядок чтения, оглавление и метаданные контейнера."""
        ...

    def render(self, page: int, bbox: Rect, dpi: int) -> Image.Image:
        """Отрендерить часть страницы (PDF/DjVu) — источник кропов для распознавания формул и рисунков."""
        ...

    def asset(self, ref: str) -> bytes:
        """Отдать ассет по ссылке: изображение из архива EPUB или страницу/картинку DjVu."""
        ...
