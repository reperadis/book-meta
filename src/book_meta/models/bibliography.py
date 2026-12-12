"""Модели библиографической записи: выходные данные книги и ссылки внутри неё (architecture §5.1–5.2)."""
from pydantic import BaseModel

from book_meta.models.location import Location
from book_meta.models.provenance import Provenance


class Person(BaseModel):
    """Участник издания: автор, редактор, переводчик или составитель."""
    family: str
    given: str | None = None               # "Иван Иванович" или "И. И."
    role: str = "author"                   # author | editor | translator | compiler
    raw: str | None = None

class FieldCandidate(BaseModel):
    """Один найденный вариант значения поля вместе с provenance.

    Нужен, когда источники расходятся (контейнер, текст, layout): победитель попадает в поле записи,
    а все варианты остаются в `BibRecord.candidates` для ревью (architecture §5.2).
    """
    value: str
    prov: Provenance

class BookIdentifiers(BaseModel):
    """Нормализованные идентификаторы книги (ISBN/ISSN/DOI, УДК/ББК и библиотечные классификации)."""

    isbn: list[str] = []                   # нормализованные, с проверенной контрольной суммой
    issn: list[str] = []
    doi: str | None = None
    udc: list[str] = []                    # УДК
    bbk: list[str] = []                    # ББК
    lcc: str | None = None                 # Library of Congress Classification
    ddc: str | None = None
    author_mark: str | None = None         # авторский знак
    grnti: str | None = None

class BibRecord(BaseModel):
    """Итоговая библиографическая запись книги.

    Собирается из метаданных контейнера, структурного оглавления, текстовых блоков (титул, колофон)
    и layout-регионов; `prov` фиксирует, какой источник победил (architecture §5.2).
    """
    entry_type: str = "book"               # book | inbook | proceedings | phdthesis | manual
    cite_key: str
    authors: list[Person] = []
    title: str | None = None
    subtitle: str | None = None
    series: str | None = None
    edition: str | None = None
    publisher: str | None = None
    address: str | None = None             # место издания
    year: int | None = None
    pages: int | None = None               # всего страниц
    language: str | None = None            # ISO 639-1
    identifiers: BookIdentifiers = BookIdentifiers()
    annotation: str | None = None          # аннотация
    candidates: dict[str, list[FieldCandidate]] = {}   # поле -> все найденные варианты
    location: Location | None = None       # где найден imprint (начало/конец)
    prov: Provenance | None = None

class BookReference(BaseModel):
    """Библиографическая ссылка внутри книги: сырой текст, разобранные поля и место (architecture §5.1)."""
    raw: str
    parsed: dict[str, str] = {}
    location: Location