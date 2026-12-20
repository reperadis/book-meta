"""Растеризация страниц PDF для layout-модели. Бэкенд выбирается автоматически (PyMuPDF -> pypdfium2)."""
from __future__ import annotations

from pathlib import Path
from typing import Protocol, Self

from PIL import Image


class PageRenderer(Protocol):
    """Контракт растеризации PDF: число страниц, рендер страницы и явное закрытие ресурсов.

    Extractors и layout получают его вместо конкретной библиотеки, поэтому PyMuPDF и pypdfium2
    взаимозаменяемы (architecture §2).
    """

    def page_count(self, path: str | Path) -> int:
        """Сколько страниц в PDF."""
        ...

    def render_page(self, path: str | Path, page_index: int, dpi: int) -> Image.Image:
        """Отрендерить страницу с нуля в RGB с заданным DPI."""
        ...

    def close(self) -> None:
        """Закрыть открытый документ и освободить ресурсы (идемпотентно)."""
        ...

    def __enter__(self) -> Self:
        """Войти в контекстный менеджер."""
        ...

    def __exit__(self, exc_type, exc, tb) -> bool:
        """Закрыть ресурсы при выходе из контекста."""
        ...


class PyMuPdfRenderer:
    """PageRenderer на PyMuPDF; держит открытый документ между вызовами, чтобы не переоткрывать файл."""

    def __init__(self) -> None:
        """Проверить зависимость при создании: так `auto` может переключиться на pdfium."""
        try:
            import pymupdf as _fitz  # noqa: PLC0415
        except ImportError:
            import fitz as _fitz  # noqa: PLC0415
        self._fitz = _fitz
        self._path: str | None = None
        self._doc = None

    def _open(self, path):
        """Вернуть документ, переоткрыв его только при смене пути."""
        if self._path != str(path):
            self.close()
            self._doc, self._path = self._fitz.open(str(path)), str(path)
        return self._doc

    def page_count(self, path) -> int:
        """Число страниц PDF."""
        return len(self._open(path))

    def render_page(self, path, page_index: int, dpi: int) -> Image.Image:
        """Отрендерить страницу в RGB с заданным DPI."""
        page = self._open(path)[page_index]
        pix = page.get_pixmap(dpi=dpi, colorspace=self._fitz.csRGB, alpha=False)
        return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)

    def close(self) -> None:
        """Закрыть открытый документ (повторный вызов безопасен)."""
        if self._doc is not None:
            self._doc.close()
        self._doc = None
        self._path = None

    def __enter__(self) -> Self:
        """Войти в контекстный менеджер."""
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        """Закрыть документ при выходе из контекста."""
        self.close()
        return False


class PdfiumRenderer:
    """PageRenderer на pypdfium2 — запасной бэкенд, если PyMuPDF недоступен."""

    def __init__(self) -> None:
        """Импортировать pypdfium2; при отсутствии пакета бросает `ImportError` для `auto`-выбора."""
        import pypdfium2  # noqa: PLC0415

        self._pdfium = pypdfium2
        self._path: str | None = None
        self._doc = None

    def _open(self, path):
        """Вернуть документ, переоткрыв его только при смене пути."""
        if self._path != str(path):
            self.close()
            self._doc, self._path = self._pdfium.PdfDocument(str(path)), str(path)
        return self._doc

    def page_count(self, path) -> int:
        """Число страниц PDF."""
        return len(self._open(path))

    def render_page(self, path, page_index: int, dpi: int) -> Image.Image:
        """Отрендерить страницу в RGB; pypdfium2 масштабирует от 72 DPI."""
        bitmap = self._open(path)[page_index].render(scale=dpi / 72)
        return bitmap.to_pil().convert("RGB")

    def close(self) -> None:
        """Закрыть открытый PDF-документ (повторный вызов безопасен)."""
        if self._doc is not None:
            self._doc.close()
        self._doc = None
        self._path = None

    def __enter__(self) -> Self:
        """Войти в контекстный менеджер."""
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        """Закрыть документ при выходе из контекста."""
        self.close()
        return False


def get_renderer(name: str = "auto") -> PageRenderer:
    """Выбрать бэкенд растеризации: auto перебирает PyMuPDF и pypdfium2, явное имя — конкретный."""
    if name == "pymupdf":
        return PyMuPdfRenderer()
    if name == "pdfium":
        return PdfiumRenderer()
    for cls in (PyMuPdfRenderer, PdfiumRenderer):
        try:
            return cls()
        except ImportError:
            continue
    raise RuntimeError("Нужен PyMuPDF или pypdfium2 для растеризации страниц PDF.")
