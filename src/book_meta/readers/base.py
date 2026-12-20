"""Контракты источника книги и его capabilities (architecture §5)."""
from __future__ import annotations

from typing import Literal, Protocol, Self

from PIL import Image
from pydantic import BaseModel, ConfigDict

from book_meta.ir import BookIR
from book_meta.models.location import Rect


class SourceCapabilities(BaseModel):
    """Явное описание возможностей источника; extractors не угадывают формат по пути."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    paged: bool = False
    render: bool = False
    text_layer: bool = False
    outline: bool = False
    dom: bool = False
    assets: bool = False
    native_mathml: bool = False


class PageSource(Protocol):
    """Capability рендеринга страниц/кропов для paged источников."""

    def render_page(self, page_index: int, dpi: int) -> Image.Image:
        """Отрендерить страницу целиком в RGB с заданным DPI."""
        ...

    def render(self, page_index: int, bbox: Rect, dpi: int) -> Image.Image:
        """Отрендерить часть страницы (PDF/DjVu) — источник кропов."""
        ...


class BookSource(Protocol):
    """Контракт источника книги, который видят pipeline и extractors.

    `read_ir` — стадия read; `render_page`/`render` и `asset` дают доступ к evidence;
    `close` и context manager управляют lifecycle открытых документов/рендереров.
    """

    format: str
    capabilities: SourceCapabilities

    def read_ir(self) -> BookIR:
        """Прочитать файл в `BookIR`: блоки, порядок чтения, оглавление и метаданные контейнера."""
        ...

    def render_page(self, page_index: int, dpi: int) -> Image.Image:
        """Отрендерить страницу целиком (если источник поддерживает render)."""
        ...

    def render(self, page_index: int, bbox: Rect, dpi: int) -> Image.Image:
        """Отрендерить часть страницы (PDF/DjVu) — источник кропов."""
        ...

    def asset(self, ref: str) -> bytes:
        """Отдать ассет по ссылке: изображение из архива EPUB или страницу/картинку DjVu."""
        ...

    def close(self) -> None:
        """Закрыть ресурсы источника (идемпотентно)."""
        ...

    def __enter__(self) -> Self:
        """Войти в контекстный менеджер."""
        ...

    def __exit__(self, exc_type, exc, tb) -> bool:
        """Закрыть ресурсы при выходе из контекста."""
        ...


class SourceBase:
    """Общая реализация lifecycle для источников."""

    def close(self) -> None:
        """Закрыть ресурсы источника; по умолчанию делать нечего."""
        return None

    def __enter__(self) -> Self:
        """Войти в контекстный менеджер."""
        return self

    def __exit__(self, exc_type, exc, tb) -> Literal[False]:
        """Закрыть ресурсы и не подавлять исключение."""
        self.close()
        return False
