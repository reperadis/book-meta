"""Результат стадии extract: всё, что извлекли из BookIR. Остальные поля добавляются по мере появления extractors."""
from __future__ import annotations

from dataclasses import dataclass, field

from book_meta.models.formula import Formula


@dataclass
class Extracted:
    """Результат стадии extract: всё, что извлекли из BookIR. Остальные поля добавляются по мере появления extractors."""

    formulas: list[Formula] = field(default_factory=list)
    # TODO: figures, tables, bibliography, references, toc
