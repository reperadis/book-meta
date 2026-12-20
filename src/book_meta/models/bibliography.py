"""Модели библиографической записи и кандидатов значений (domain-model §5–6)."""
from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from book_meta.models.location import Location
from book_meta.models.provenance import Provenance

T = TypeVar("T")


class Person(BaseModel):
    """Участник издания: автор; структурированные части не выдумываются без уверенности."""

    model_config = ConfigDict(extra="forbid")

    family: str | None = None
    given: str | None = None
    raw: str


class FieldCandidate(BaseModel, Generic[T]):
    """Один найденный вариант значения поля вместе с provenance и Location."""

    model_config = ConfigDict(extra="forbid")

    value: T
    provenance: Provenance
    location: Location | None = None
    raw_value: str | None = None
    normalization_notes: list[str] = Field(default_factory=list)


class ResolutionDecision(BaseModel):
    """Решение resolver-а по полю: выбранный кандидат, причина и альтернативы."""

    model_config = ConfigDict(extra="forbid")

    field_path: str
    selected_candidate_id: str | None = None
    reason_code: str
    alternatives_considered: list[str] = Field(default_factory=list)
    needs_review: bool = False


class BookIdentifiers(BaseModel):
    """Нормализованные идентификаторы книги (ISBN/ISSN/DOI, УДК/ББК и классификации)."""

    model_config = ConfigDict(extra="forbid")

    isbn: list[str] = Field(default_factory=list)
    issn: list[str] = Field(default_factory=list)
    doi: str | None = None
    udc: list[str] = Field(default_factory=list)      # УДК
    bbk: list[str] = Field(default_factory=list)      # ББК
    lcc: str | None = None
    ddc: str | None = None
    author_mark: str | None = None
    grnti: str | None = None


class BibRecord(BaseModel):
    """Итоговая библиографическая запись книги.

    `candidates` и `resolutions` сохраняют альтернативы и причину выбора, а не только
    финальное значение.
    """

    model_config = ConfigDict(extra="forbid")

    entry_type: str = "book"               # book | inbook | proceedings | phdthesis | manual
    cite_key: str
    authors: list[Person] = Field(default_factory=list)
    title: str | None = None
    subtitle: str | None = None
    publication_kind: str | None = None
    series: str | None = None
    edition: str | None = None
    publisher: str | None = None
    locations: list[str] = Field(default_factory=list)
    year: int | None = None
    pages: int | None = None
    language: str | None = None
    identifiers: BookIdentifiers = Field(default_factory=BookIdentifiers)
    annotation: str | None = None
    candidates: dict[str, list[FieldCandidate[Any]]] = Field(default_factory=dict)
    resolutions: dict[str, ResolutionDecision] = Field(default_factory=dict)
    extensions: dict[str, JsonValue] = Field(default_factory=dict)
    location: Location | None = None
    prov: Provenance | None = None


class BookReference(BaseModel):
    """Библиографическая ссылка внутри книги (переходная модель, не для всех видов ссылок)."""

    model_config = ConfigDict(extra="forbid")

    raw: str
    parsed: dict[str, str] = Field(default_factory=dict)
    location: Location
