"""Результат стадии extract: всё, что извлекли из BookIR, до сборки в `BookDocument`."""
from __future__ import annotations

from dataclasses import dataclass, field

from book_meta.models.bibliography import BibRecord
from book_meta.models.cover import Cover
from book_meta.models.figure import Figure
from book_meta.models.formula import Formula
from book_meta.models.issues import ExtractionIssue
from book_meta.models.table import Table


@dataclass
class Extracted:
    """Промежуточный контейнер стадии extract до сборки в `BookDocument` (architecture §7–8)."""

    formulas: list[Formula] = field(default_factory=list)
    figures: list[Figure] = field(default_factory=list)
    tables: list[Table] = field(default_factory=list)
    covers: list[Cover] = field(default_factory=list)
    issues: list[ExtractionIssue] = field(default_factory=list)
    bibliography: BibRecord | None = None
