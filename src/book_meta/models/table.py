"""Модель извлечённой таблицы (domain-model §9.2)."""
from __future__ import annotations

from book_meta.models.element import LocatedElement


class Table(LocatedElement):
    """Табличный регион с Location/preview; cells/html заполняются только при наличии evidence."""

    text: str | None = None
    html: str | None = None
    cells: list[list[str]] | None = None
