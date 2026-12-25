"""PDF -> BookIR.

Layout-модель находит регионы (detection), PyMuPDF достаёт текстовый слой внутри каждого региона.
Каждый регион становится блоком; сам регион лежит в `block.raw["region"]`, поэтому по IR можно
повторить любой шаг распознавания, не перечитывая файл (architecture §3.1).

TODO: порядок чтения для многоколоночной вёрстки (сейчас сверху вниз, слева направо);
      оглавление (закладки), page_labels, шрифты и кегль, векторные группы (BlockKind.VECTOR);
      повёрнутые страницы.
"""
from __future__ import annotations

import logging
from collections import Counter
from pathlib import Path

from PIL import Image

from book_meta.ir import Block, BlockKind, BookIR
from book_meta.models.location import Location, PageAnchor, Rect, zone_of
from book_meta.readers.layout_base import LayoutAdapter, Region, RegionKind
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
    """Возвращает модуль PyMuPDF, поддерживая оба имени импорта: `pymupdf` и старый `fitz`."""
    try:
        import pymupdf  # noqa: PLC0415
    except ImportError:
        import fitz as pymupdf  # noqa: PLC0415
    return pymupdf


def _region_text(pdf_page, region: Region, pymupdf_module) -> str | None:
    """Возвращает текст текстового слоя PDF внутри bbox региона.

    `pdf_page` — объект Page из PyMuPDF, полученный как `document[page_index]` в `_build_blocks`.
    Метод `pdf_page.get_text(...)` принадлежит PyMuPDF: здесь он извлекает только текст из
    прямоугольника `clip`, пересчитанного из нормированных координат региона (0..1) в пункты
    страницы. Пробелы и переносы нормализуются в одну строку; пустой результат -> `None`.
    """
    page_rect = pdf_page.rect
    clip = pymupdf_module.Rect(
        region.bbox.x0 * page_rect.width,
        region.bbox.y0 * page_rect.height,
        region.bbox.x1 * page_rect.width,
        region.bbox.y1 * page_rect.height,
    )
    text = pdf_page.get_text("text", clip=clip)
    return " ".join(text.split()) or None


def _build_blocks(document, page_indices: list[int], regions_by_page: dict[int, list[Region]],
                  n_pages: int) -> list[Block]:
    """Собирает список блоков `BookIR` по выбранным страницам PDF.

    Параметры:
      * `document` — уже открытый документ PyMuPDF (`pymupdf.Document`) из `PdfSource.read_ir`;
        здесь из него берутся страницы (`document[page_index]`) и их размеры;
      * `page_indices` — физические индексы страниц (с 0) в порядке чтения;
      * `regions_by_page` — регионы layout-модели, сгруппированные по `page_index`;
      * `n_pages` — общее число страниц в файле, нужно для поля `Location.progress`.

    Между листами добавляется `PAGE_BREAK`. Каждый регион превращается в блок: `MATH` сохраняет
    текстовый слой в `raw["text_layer"]`, а сам регион — в `raw["region"]`.
    """
    pymupdf_module = _pymupdf()
    blocks: list[Block] = []
    per_kind: Counter[BlockKind] = Counter()

    def add(kind: BlockKind, page_index: int, bbox: Rect | None, text: str | None, raw: dict) -> None:
        """Добавляет блок с уникальным `idx`, `Location` и сквозным `order` внутри своего вида."""
        block_idx = len(blocks)
        location = Location(
            order=per_kind[kind],
            block_idx=block_idx,
            page=PageAnchor(
                page_index=page_index,
                bbox=bbox,
                zone=zone_of(bbox) if bbox else None,
            ),
            progress=page_index / n_pages if n_pages else None,
        )
        per_kind[kind] += 1
        blocks.append(Block(idx=block_idx, kind=kind, text=text, loc=location, raw=raw))

    for page_number, page_index in enumerate(page_indices):
        if page_number > 0:
            add(BlockKind.PAGE_BREAK, page_index, None, None, {})

        pdf_page = document[page_index]
        page_regions = regions_by_page.get(page_index, [])
        for region in page_regions:
            text = _region_text(pdf_page, region, pymupdf_module)
            kind = _KIND.get(region.kind, BlockKind.PARAGRAPH)
            raw = {"region": region.model_dump(mode="json")}
            if kind == BlockKind.MATH:
                # заготовка для каскада: текстовый слой внутри bbox (ветка "текстовый слой PDF")
                raw["text_layer"] = text
                text = None
            add(kind, page_index, region.bbox, text, raw)

        log.info("read: page %d/%d -> %d blocks", page_index + 1, n_pages, len(page_regions))

    return blocks


class PdfSource:
    """`BookSource` для PDF: читает блоки и регионы через PyMuPDF и умеет рендерить страницы."""

    format = "pdf"

    def __init__(self, path: str | Path, *, layout: LayoutAdapter, renderer: PageRenderer, pages: str | None = None):
        self.path = Path(path)
        self.layout = layout
        self.renderer = renderer
        self.pages = pages  # спецификация '5-9', с единицы

    def read_ir(self) -> BookIR:
        """Строит `BookIR`: прогоняет layout-модель по выбранным страницам и сохраняет регионы с текстом."""
        pymupdf_module = _pymupdf()
        with pymupdf_module.open(str(self.path)) as doc:
            n_pages = len(doc)
            selected = parse_page_spec(self.pages, n_pages)
            page_indices = list(range(n_pages)) if selected is None else selected

            regions_by_page: dict[int, list[Region]] = {}
            for region in self.layout.regions(self.path, selected):
                regions_by_page.setdefault(region.page_index, []).append(region)

            blocks = _build_blocks(doc, page_indices, regions_by_page, n_pages)
            container_meta = {key: [value] for key, value in (doc.metadata or {}).items() if value}

        return BookIR(
            source_path=str(self.path),
            format="pdf",
            container_meta=container_meta,
            toc=[],  # TODO: закладки PDF -> TocNode
            blocks=blocks,
            n_pages=n_pages,
            page_labels={},
        )

    def render(self, page: int, bbox: Rect, dpi: int) -> Image.Image:
        """Рендерит страницу в заданном dpi и вырезает из неё область `bbox`."""
        img = self.renderer.render_page(self.path, page, dpi)
        width, height = img.size
        return img.crop((
            int(bbox.x0 * width),
            int(bbox.y0 * height),
            int(bbox.x1 * width),
            int(bbox.y1 * height),
        ))

    def asset(self, ref: str) -> bytes:
        """Достаёт вложенный ресурс PDF по ссылке; пока не реализовано."""
        # TODO
        raise NotImplementedError("PDF: assets (растровые рисунки, векторные группы) - TODO")
