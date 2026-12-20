"""Доменное оглавление книги; не зависит от evidence-модуля `book_meta.ir`."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class TocNode(BaseModel):
    """Узел иерархического оглавления (EPUB nav/NCX, закладки PDF, страницы оглавления)."""

    model_config = ConfigDict(extra="forbid")

    title: str
    level: int = Field(ge=0)
    block_idx: int | None = Field(default=None, ge=0)
    children: list["TocNode"] = Field(default_factory=list)


TocNode.model_rebuild()
