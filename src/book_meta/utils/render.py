"""Растеризация страниц PDF для моделей. Бэкенд выбирается автоматически (PyMuPDF -> pypdfium2).

TODO: когда будет готов `readers/pdf_*.py`, заменить на `BookReader.render_region`.
"""
from __future__ import annotations

from pathlib import Path
from typing import Protocol

from PIL import Image


class PageRenderer(Protocol):
    """Интерфейс растеризации страниц PDF для layout- и formula-моделей."""

    def page_count(self, path: str | Path) -> int: ...
    def render_page(self, path: str | Path, page_index: int, dpi: int) -> Image.Image: ...


class PyMuPdfRenderer:
    """`PageRenderer` на PyMuPDF: держит открытый документ и переиспользует его между страницами."""

    def __init__(self) -> None:
        try:
            import pymupdf as fitz  # noqa: PLC0415
        except ImportError:
            import fitz  # noqa: PLC0415
        self._fitz = fitz
        self._path: str | None = None
        self._doc = None

    def _open(self, path: str | Path):
        """Открывает документ при смене пути и возвращает закэшированный объект документа."""
        path_str = str(path)
        if self._path != path_str:
            if self._doc is not None:
                self._doc.close()
            self._doc = self._fitz.open(path_str)
            self._path = path_str
        return self._doc

    def page_count(self, path: str | Path) -> int:
        """Возвращает число страниц PDF."""
        return len(self._open(path))

    def render_page(self, path: str | Path, page_index: int, dpi: int) -> Image.Image:
        """Растеризует страницу `page_index` (с 0) в RGB-изображение с заданным dpi."""
        page = self._open(path)[page_index]
        pixmap = page.get_pixmap(dpi=dpi, colorspace=self._fitz.csRGB, alpha=False)
        return Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)


class PdfiumRenderer:
    """`PageRenderer` на pypdfium2 — запасной бэкенд, если PyMuPDF недоступен."""

    def __init__(self) -> None:
        import pypdfium2  # noqa: PLC0415

        self._pdfium = pypdfium2
        self._path: str | None = None
        self._doc = None

    def _open(self, path: str | Path):
        """Открывает документ при смене пути и возвращает закэшированный объект документа."""
        path_str = str(path)
        if self._path != path_str:
            self._doc = self._pdfium.PdfDocument(path_str)
            self._path = path_str
        return self._doc

    def page_count(self, path: str | Path) -> int:
        """Возвращает число страниц PDF."""
        return len(self._open(path))

    def render_page(self, path: str | Path, page_index: int, dpi: int) -> Image.Image:
        """Растеризует страницу `page_index` (с 0), пересчитывая dpi в масштаб pdfium (72 dpi = 1.0)."""
        bitmap = self._open(path)[page_index].render(scale=dpi / 72)
        return bitmap.to_pil().convert("RGB")


def get_renderer(name: str = "auto") -> PageRenderer:
    """Возвращает рендерер по имени (`auto | pymupdf | pdfium`); `auto` пробует бэкенды по очереди."""
    if name == "pymupdf":
        return PyMuPdfRenderer()
    if name == "pdfium":
        return PdfiumRenderer()
    for renderer_class in (PyMuPdfRenderer, PdfiumRenderer):
        try:
            return renderer_class()
        except ImportError:
            continue
    raise RuntimeError("Нужен PyMuPDF или pypdfium2 для растеризации страниц PDF.")
