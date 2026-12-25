from __future__ import annotations

from pydantic import BaseModel, Field

from book_meta.models.location import Location
from book_meta.models.provenance import Provenance


class Person(BaseModel):
    family: str
    given: str | None = None               # "Иван Иванович" или "И. И."
    role: str = "author"                   # author | editor | translator | compiler
    raw: str | None = None


class FieldCandidate(BaseModel):
    value: str
    prov: Provenance


class BookIdentifiers(BaseModel):
    isbn: list[str] = Field(default_factory=list)   # нормализованные, с проверенной контрольной суммой
    issn: list[str] = Field(default_factory=list)
    doi: str | None = None
    udc: list[str] = Field(default_factory=list)    # УДК
    bbk: list[str] = Field(default_factory=list)    # ББК
    lcc: str | None = None                 # Library of Congress Classification
    ddc: str | None = None
    author_mark: str | None = None         # авторский знак
    grnti: str | None = None


class BibRecord(BaseModel):
    """Библиографическая запись книги: авторы, выходные данные, идентификаторы и кандидаты полей."""

    entry_type: str = "book"               # book | inbook | proceedings | phdthesis | manual
    cite_key: str
    authors: list[Person] = Field(default_factory=list)
    title: str | None = None
    subtitle: str | None = None
    series: str | None = None
    edition: str | None = None
    publisher: str | None = None
    address: str | None = None             # место издания
    year: int | None = None
    pages: int | None = None               # всего страниц
    language: str | None = None            # ISO 639-1
    identifiers: BookIdentifiers = Field(default_factory=BookIdentifiers)
    annotation: str | None = None          # аннотация
    candidates: dict[str, list[FieldCandidate]] = Field(default_factory=dict)  # поле -> все найденные варианты
    location: Location | None = None       # где найден imprint (начало/конец)
    prov: Provenance | None = None


class BookReference(BaseModel):            # опционально: список литературы внутри книги
    raw: str
    parsed: dict[str, str] = Field(default_factory=dict)
    location: Location
