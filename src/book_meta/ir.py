"""Независимое от формата представление книги (`BookIR`) — то, что лежит в файле."""
from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from book_meta.models.location import Location, Rect
from book_meta.models.toc import TocNode


class RegionKind(StrEnum):
    """Наш словарь видов регионов; layout-метки модели переводятся в него."""

    TEXT = "text"
    TITLE = "title"
    SECTION_HEADER = "section_header"
    ABSTRACT = "abstract"
    FORMULA = "formula"
    FORMULA_NUMBER = "formula_number"
    PICTURE = "picture"
    CAPTION = "caption"
    TABLE = "table"
    FOOTNOTE = "footnote"
    PAGE_HEADER = "page_header"
    PAGE_FOOTER = "page_footer"
    PAGE_NUMBER = "page_number"
    ALGORITHM = "algorithm"
    REFERENCE = "reference"
    TOC = "toc"
    ASIDE = "aside"
    OTHER = "other"


# Регионы, внутри которых может стоять inline-формула.
TEXT_LIKE = frozenset({
    RegionKind.TEXT, RegionKind.TITLE, RegionKind.SECTION_HEADER, RegionKind.ABSTRACT,
    RegionKind.CAPTION, RegionKind.FOOTNOTE, RegionKind.REFERENCE, RegionKind.TOC, RegionKind.ASIDE,
})


class Region(BaseModel):
    """Регион разметки страницы от LayoutAdapter: вид, bbox 0..1 и уверенность модели.

    Это результат detection, а не recognition: регион лишь говорит «здесь формула/таблица/текст».
    """

    model_config = ConfigDict(extra="forbid")

    kind: RegionKind
    raw_label: str                  # метка модели как есть
    bbox: Rect                      # нормированный 0..1, начало - левый верхний угол
    page_index: int = Field(ge=0)   # с 0
    confidence: float = Field(ge=0, le=1)


class BlockKind(StrEnum):
    """Вид блока в порядке чтения. `MATH`, `IMAGE` и `TABLE` — заготовки для распознавания."""

    HEADING = "heading"
    PARAGRAPH = "paragraph"
    MATH = "math"            # выключная формула (MathML / регион PDF)
    IMAGE = "image"          # растр
    VECTOR = "vector"        # векторная группа (PDF drawings / <svg>)
    CAPTION = "caption"
    TABLE = "table"
    PAGE_BREAK = "page_break"
    FOOTNOTE = "footnote"


class Block(BaseModel):
    """Одна единица порядка чтения плюс evidence, нужное, чтобы интерпретировать её позже.

    Блок — ещё не доменный объект: `Formula`/`Figure` создаются extractor-ами и ссылаются на блок
    через `Location`. `raw` хранит MathML, xref, svg, DOM-путь и т.п.
    """

    model_config = ConfigDict(extra="forbid")

    idx: int = Field(ge=0)                 # порядковый номер в IR
    kind: BlockKind
    text: str | None = None
    loc: Location
    font_size: float | None = None         # PDF: доминирующий кегль
    fonts: list[str] = Field(default_factory=list)
    raw: dict = Field(default_factory=dict)  # mathml, xref, svg, dom_path, ...


class BookIR(BaseModel):
    """Точное представление источника: блоки, порядок чтения, оглавление и метаданные контейнера."""

    model_config = ConfigDict(extra="forbid")

    source_path: str
    format: str                            # "epub" | "pdf" | "djvu"
    container_meta: dict[str, list[str]]   # OPF dc:* / PDF Info+XMP
    toc: list[TocNode]
    blocks: list[Block]
    n_pages: int | None = None             # только PDF/DjVu
    page_labels: dict[int, str] = Field(default_factory=dict)  # physical idx -> "xii", "17"
