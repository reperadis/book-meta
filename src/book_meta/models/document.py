"""Итоговый документ книги `BookDocument` schema 2.0 (domain-model §10)."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

from book_meta.models.bibliography import BibRecord
from book_meta.models.book_file import SourceInfo
from book_meta.models.cover import Cover
from book_meta.models.figure import Figure
from book_meta.models.formula import Formula
from book_meta.models.issues import ExtractionIssue
from book_meta.models.pagination import PaginationProfile
from book_meta.models.table import Table
from book_meta.models.toc import TocNode

SCHEMA_VERSION = "2.0"


class BookDocument(BaseModel):
    """То, что мы заключили о книге: библиография, элементы, оглавление, issues и stats.

    Metadata-first: основной текст книги сюда не входит — он остаётся в `BookIR` как evidence.
    Полная доменная модель не урезается ради exporter: компактные представления делаются
    отдельными projections.
    """

    model_config = ConfigDict(extra="forbid")

    schema_version: str = SCHEMA_VERSION
    book_id: str
    source: SourceInfo
    bibliography: BibRecord
    formulas: list[Formula] = Field(default_factory=list)
    figures: list[Figure] = Field(default_factory=list)
    tables: list[Table] = Field(default_factory=list)
    covers: list[Cover] = Field(default_factory=list)
    toc: list[TocNode] = Field(default_factory=list)
    pagination: PaginationProfile | None = None
    issues: list[ExtractionIssue] = Field(default_factory=list)
    stats: dict[str, JsonValue] = Field(default_factory=dict)
    extensions: dict[str, JsonValue] = Field(default_factory=dict)
    # Compatibility projection для старых потребителей; источник истины — structured issues.
    warnings: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _compat_warnings(self) -> "BookDocument":
        """Если warnings не заданы явно, построить строки из structured issues."""
        if not self.warnings and self.issues:
            self.warnings = [f"{issue.code}: {issue.message}" for issue in self.issues]
        return self
