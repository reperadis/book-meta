"""PDF -> BookIR.

Layout-модель находит регионы (detection), PyMuPDF достаёт текстовый слой внутри каждого региона.
Каждый регион становится блоком; сам регион лежит в `block.raw["region"]`, поэтому по IR можно
повторить любой шаг распознавания, не перечитывая файл (architecture §6).
"""
from __future__ import annotations

import logging
from collections import Counter
from pathlib import Path

from PIL import Image

from book_meta.ir import Block, BlockKind, BookIR, RegionKind
from book_meta.models.location import Location, PageAnchor, PageKind, Rect
from book_meta.readers.base import SourceBase, SourceCapabilities
from book_meta.readers.layout_base import LayoutAdapter
from book_meta.utils.pages import parse_page_spec
from book_meta.utils.render import PageRenderer

log = logging.getLogger(__name__)

_KIND = {
    RegionKind.TITLE: BlockKind.HEADING,
    RegionKind.SECTION_HEADER: BlockKind.HEADING,
    RegionKind.FORMULA: BlockKind.MATH,
    RegionKind.PICTURE: BlockKind.IMAGE,
    RegionKind.TABLE: BlockKind.TABLE,
    RegionKind.CAPTION: BlockKind.CAPTION,
    RegionKind.FOOTNOTE: BlockKind.FOOTNOTE,
}  # всё остальное (текст, колонтитулы, номера, ...) - PARAGRAPH; точная роль видна в raw["region"]["kind"]


def _pymupdf():
    """Импортировать PyMuPDF: новый пакет называется `pymupdf`, старый — `fitz`."""
    try:
        import pymupdf  # noqa: PLC0415
    except ImportError:
        import fitz as pymupdf  # noqa: PLC0415
    return pymupdf


class PdfSource(SourceBase):
    """`BookSource` для PDF: layout-регионы + текстовый слой -> `BookIR`.

    Layout-модель выполняет detection, PyMuPDF — извлечение текста. `render_page`/`render`
    отдают страницу/кроп через переданный renderer, `close` закрывает его.
    """

    format = "pdf"
    capabilities = SourceCapabilities(paged=True, render=True, text_layer=True)

    def __init__(self, path: str | Path, *, layout: LayoutAdapter, renderer: PageRenderer, pages: str | None = None):
        """`pages` — спецификация из CLI ('5-9', с единицы); None — вся книга."""
        self.path = Path(path)
        self.layout = layout
        self.renderer = renderer
        self.pages = pages  # спецификация '5-9', с единицы

    def read_ir(self) -> BookIR:
        """Стадия read для PDF: регионы layout + текст внутри каждого -> блоки `BookIR`.

        Layout вызывается один раз, регион сохраняется в `block.raw["region"]`; для `MATH` текст слоя
        кладётся в `raw["text_layer"]`, чтобы каскад мог попробовать дешёвую ветку.
        """
        pymupdf = _pymupdf()
        with pymupdf.open(str(self.path)) as doc:
            n_pages = len(doc)
            selected = parse_page_spec(self.pages, n_pages)
            page_indices = list(range(n_pages)) if selected is None else selected

            by_page: dict[int, list] = {}
            for r in self.layout.regions(self.path, selected):
                by_page.setdefault(r.page_index, []).append(r)

            blocks: list[Block] = []
            per_kind: Counter[BlockKind] = Counter()

            def add(kind: BlockKind, page_index: int, bbox: Rect | None, text: str | None, raw: dict) -> None:
                """Добавить блок в IR: посчитать `order` для вида, зону, прогресс и индекс в списке."""
                idx = len(blocks)
                loc = Location(
                    order=per_kind[kind],
                    block_idx=idx,
                    page=PageAnchor(
                        page_index=page_index,
                        page_number=page_index + 1,
                        kind=PageKind.PHYSICAL,
                        bbox=bbox,
                    ),
                    progress=page_index / n_pages if n_pages else None,
                )
                per_kind[kind] += 1
                blocks.append(Block(idx=idx, kind=kind, text=text, loc=loc, raw=raw))

            for n, page_index in enumerate(page_indices):
                if n > 0:
                    add(BlockKind.PAGE_BREAK, page_index, None, None, {})
                page = doc[page_index]
                w, h = page.rect.width, page.rect.height
                for r in by_page.get(page_index, []):
                    clip = pymupdf.Rect(r.bbox.x0 * w, r.bbox.y0 * h, r.bbox.x1 * w, r.bbox.y1 * h)
                    text = " ".join(page.get_text("text", clip=clip).split()) or None
                    kind = _KIND.get(r.kind, BlockKind.PARAGRAPH)
                    raw = {"region": r.model_dump(mode="json")}
                    if kind == BlockKind.MATH:
                        # заготовка для каскада: текстовый слой внутри bbox (ветка "текстовый слой PDF")
                        raw["text_layer"] = text
                        text = None
                    add(kind, page_index, r.bbox, text, raw)
                log.info("read: page %d/%d -> %d blocks", page_index + 1, n_pages, len(by_page.get(page_index, [])))

            container_meta = {k: [v] for k, v in (doc.metadata or {}).items() if v}

        return BookIR(
            source_path=str(self.path),
            format="pdf",
            container_meta=container_meta,
            toc=[],  # TODO: закладки PDF -> TocNode
            blocks=blocks,
            n_pages=n_pages,
            page_labels={},
        )

    def render_page(self, page_index: int, dpi: int) -> Image.Image:
        """Отрендерить страницу PDF через общий renderer прогона."""
        return self.renderer.render_page(self.path, page_index, dpi)

    def render(self, page: int, bbox: Rect, dpi: int) -> Image.Image:
        """Отрендерить страницу целиком и вырезать `bbox` — кроп для моделей распознавания."""
        img = self.render_page(page, dpi)
        w, h = img.size
        return img.crop((int(bbox.x0 * w), int(bbox.y0 * h), int(bbox.x1 * w), int(bbox.y1 * h)))

    def asset(self, ref: str) -> bytes:
        """Ассет PDF (растровый рисунок, векторная группа) — пока не реализовано."""
        raise NotImplementedError("PDF: assets (растровые рисунки, векторные группы) - TODO")

    def close(self) -> None:
        """Закрыть renderer (открытый PDF-документ)."""
        close = getattr(self.renderer, "close", None)
        if callable(close):
            close()
