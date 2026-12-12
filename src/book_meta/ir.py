"""Независимое от формата представление книги (`BookIR`) — то, что лежит в файле (architecture §3.1, §5)."""
from enum import StrEnum
from pydantic import BaseModel, Field

from book_meta.models.location import Location

class BlockKind(StrEnum):
    """Вид блока в порядке чтения. `MATH`, `IMAGE` и `TABLE` — заготовки для распознавания (architecture §5)."""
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
    """Одна единица порядка чтения плюс evidence, нужное, чтобы интерпретировать её позже (architecture §5).

    Блок — ещё не доменный объект: `Formula`/`Figure` создаются extractor-ами и ссылаются на блок через
    `Location`. Поэтому здесь нет готовой семантики: `raw` хранит MathML, xref, svg, DOM-путь и т.п.
    """
    idx: int                               # порядковый номер в IR
    kind: BlockKind
    text: str | None = None
    loc: Location                        # см. §3.1
    font_size: float | None = None         # PDF: доминирующий кегль
    fonts: list[str] = Field(default_factory=list)
    raw: dict = Field(default_factory=dict)  # mathml, xref, svg, dom_path, ...

class TocNode(BaseModel):
    """Узел иерархического оглавления (EPUB nav/NCX, закладки PDF, страницы оглавления)."""
    title: str
    level: int
    block_idx: int | None = None
    children: list["TocNode"] = Field(default_factory=list)

class BookIR(BaseModel):
    """Точное представление источника: блоки, порядок чтения, оглавление и метаданные контейнера.

    Строится стадией `read` и служит evidence для распознавания (architecture §3.1). Может быть
    большим и некрасивым: `raw` каждого блока хранит достаточно данных, чтобы повторить шаг
    распознавания, не перечитывая файл.
    """
    source_path: str
    format: str                            # "epub" | "pdf"
    container_meta: dict[str, list[str]]   # OPF dc:* / PDF Info+XMP
    toc: list[TocNode]
    blocks: list[Block]
    n_pages: int | None = None             # только PDF
    page_labels: dict[int, str] = Field(default_factory=dict)  # physical idx -> "xii", "17"
