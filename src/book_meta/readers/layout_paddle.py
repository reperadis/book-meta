"""LayoutAdapter на PP-DocLayout (PaddleOCR 3.x), работает на CPU.

Страница растеризуется в `layout_dpi`, модель возвращает регионы с метками, мы переводим их в `Region`
с нормированным bbox. Эвристики над регионами - в `book_meta.rules.regions` (применяются позже).

TODO: регионы для EPUB не нужны (там DOM).
TODO: пропускать страницы без шансов на формулы/рисунки (например, по шрифтам) - параметр `pages` уже есть.
"""
from __future__ import annotations

import logging
from collections.abc import Iterable
from pathlib import Path

from PIL import Image

from book_meta.models.location import Rect
from book_meta.readers.layout_base import Region, RegionKind
from book_meta.utils.paddle_runtime import (
    PaddleSettings,
    common_kwargs,
    import_paddleocr,
    pil_to_bgr,
    result_data,
)
from book_meta.utils.render import PageRenderer, get_renderer

log = logging.getLogger(__name__)

# Метки PP-DocLayout (семейства L/M/S и plus) -> наши виды регионов. Неизвестная метка -> OTHER.
LABEL_MAP: dict[str, RegionKind] = {
    "text": RegionKind.TEXT,
    "doc_title": RegionKind.TITLE,
    "paragraph_title": RegionKind.SECTION_HEADER,
    "abstract": RegionKind.ABSTRACT,
    "content": RegionKind.TOC,
    "formula": RegionKind.FORMULA,
    "formula_number": RegionKind.FORMULA_NUMBER,
    "image": RegionKind.PICTURE,
    "chart": RegionKind.PICTURE,
    "figure_title": RegionKind.CAPTION,
    "table_title": RegionKind.CAPTION,
    "chart_title": RegionKind.CAPTION,
    "figure_table_chart_title": RegionKind.CAPTION,
    "table": RegionKind.TABLE,
    "footnote": RegionKind.FOOTNOTE,
    "header": RegionKind.PAGE_HEADER,
    "footer": RegionKind.PAGE_FOOTER,
    "number": RegionKind.PAGE_NUMBER,
    "algorithm": RegionKind.ALGORITHM,
    "reference": RegionKind.REFERENCE,
    "reference_content": RegionKind.REFERENCE,
    "aside_text": RegionKind.ASIDE,
}


def map_label(label: str) -> RegionKind:
    """Переводит метку PP-DocLayout в наш `RegionKind`; неизвестные метки -> `OTHER`."""
    return LABEL_MAP.get(label, RegionKind.OTHER)


def _clamp(value: float) -> float:
    """Ограничивает нормированную координату диапазоном 0..1."""
    return min(1.0, max(0.0, value))


class PaddleLayout:
    """`LayoutAdapter` на модели PP-DocLayout из PaddleOCR 3.x."""

    name = "paddle"

    def __init__(self, settings: PaddleSettings | None = None, renderer: PageRenderer | None = None, detector=None):
        self.settings = settings or PaddleSettings()
        self._renderer = renderer
        self._detector = detector  # можно подставить заглушку в тестах

    @property
    def renderer(self) -> PageRenderer:
        """Лениво создаёт рендерер страниц при первом обращении."""
        if self._renderer is None:
            self._renderer = get_renderer()
        return self._renderer

    @property
    def detector(self):
        """Лениво загружает модель PP-DocLayout с настройками из `PaddleSettings`."""
        if self._detector is None:
            settings = self.settings
            kwargs = {**common_kwargs(settings), "model_name": settings.layout_model}
            if settings.layout_model_dir:
                kwargs["model_dir"] = str(settings.layout_model_dir)
            if settings.layout_threshold is not None:
                kwargs["threshold"] = settings.layout_threshold
            self._detector = import_paddleocr().LayoutDetection(**kwargs)
        return self._detector

    def detect_image(self, img: Image.Image, page_index: int) -> list[Region]:
        """Одна страница (уже растеризованная) -> регионы в порядке сверху вниз, слева направо."""
        width, height = img.size
        response = self.detector.predict(pil_to_bgr(img), batch_size=1)
        boxes = result_data(response[0]).get("boxes", []) if response else []
        regions: list[Region] = []
        for box in boxes:
            x0, y0, x1, y1 = box["coordinate"]
            rect = Rect(
                x0=_clamp(x0 / width),
                y0=_clamp(y0 / height),
                x1=_clamp(x1 / width),
                y1=_clamp(y1 / height),
            )
            regions.append(Region(
                kind=map_label(box["label"]),
                raw_label=box["label"],
                bbox=rect,
                page_index=page_index,
                confidence=float(box["score"]),
            ))
        regions.sort(key=lambda r: (r.bbox.y0, r.bbox.x0))
        return regions

    def regions(self, pdf_path: str | Path, pages: Iterable[int] | None = None) -> list[Region]:
        """Растеризует выбранные страницы через `PageRenderer` и возвращает регионы всех страниц."""
        page_count = self.renderer.page_count(pdf_path)
        if pages is None:
            indices = range(page_count)
        else:
            indices = sorted({page for page in pages if 0 <= page < page_count})

        regions: list[Region] = []
        for page_index in indices:
            img = self.renderer.render_page(pdf_path, page_index, self.settings.layout_dpi)
            found = self.detect_image(img, page_index)
            log.info("layout: page %d/%d -> %d regions", page_index + 1, page_count, len(found))
            regions.extend(found)
        return regions
