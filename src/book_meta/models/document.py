from __future__ import annotations

from pydantic import BaseModel, Field

from book_meta.ir import TocNode
from book_meta.models.bibliography import BibRecord, BookReference
from book_meta.models.figure import Figure
from book_meta.models.formula import Formula


class BookDocument(BaseModel):
    """Итоговый metadata-first документ книги, который пишется в `book.json`."""

    schema_version: str = "1.0"
    book_id: str
    source: dict                           # {"file": ..., "sha256": ..., "format": "epub", "size": ...}
    bibliography: BibRecord
    formulas: list[Formula] = Field(default_factory=list)
    figures: list[Figure] = Field(default_factory=list)
    references: list[BookReference] = Field(default_factory=list)
    toc: list[TocNode] = Field(default_factory=list)
    stats: dict = Field(default_factory=dict)   # счётчики, время, версии моделей
    warnings: list[str] = Field(default_factory=list)
