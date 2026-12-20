"""Общий доменный контракт расположенного в книге элемента (domain-model §7)."""
from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from book_meta.models.artifacts import ElementAssets
from book_meta.models.issues import ExtractionIssue
from book_meta.models.location import Location
from book_meta.models.provenance import Provenance

# Номер может быть числом ("2.3"), буквенным ("A.1") или смешанным ("1.2a").
_NUMBER = re.compile(r"[0-9A-Za-zА-Яа-я]+(?:[.\-][0-9A-Za-zА-Яа-я]+)*")


def normalize_number(value: str | None) -> str | None:
    """Нормализовать номер элемента: убрать внешние скобки и проверить допустимый шаблон."""
    if value is None:
        return None
    normalized = value.strip().strip("()")
    if not _NUMBER.fullmatch(normalized):
        raise ValueError("номер должен состоять из цифр, букв, точек или дефисов")
    return normalized


class LocatedElement(BaseModel):
    """Базовый контракт формулы, рисунка, таблицы и обложки."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    location: Location
    number: str | None = None
    number_raw: str | None = None
    title: str | None = Field(default=None, max_length=500)
    caption: str | None = None
    assets: ElementAssets = Field(default_factory=ElementAssets)
    provenance: Provenance
    issues: list[ExtractionIssue] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _capture_number_raw(cls, data: object) -> object:
        """Сохранить исходную запись номера, если `number_raw` не передан явно."""
        if (
            isinstance(data, dict)
            and data.get("number") is not None
            and data.get("number_raw") is None
        ):
            data = dict(data)
            data["number_raw"] = data["number"]
        return data

    @field_validator("title")
    @classmethod
    def _check_title(cls, value: str | None) -> str | None:
        """Название может отсутствовать, но не может быть пустой строкой."""
        if value is not None and value == "":
            raise ValueError("название элемента не может быть пустым")
        return value

    @field_validator("number")
    @classmethod
    def _check_number(cls, value: str | None) -> str | None:
        """Проверить и нормализовать номер элемента."""
        return normalize_number(value)

    @model_validator(mode="after")
    def _require_complete_location(self) -> "LocatedElement":
        """Принятый элемент MVP обязан иметь page anchor (включая synthetic) и vertical_zone."""
        if self.location.page is None:
            raise ValueError("принятый элемент должен иметь page anchor")
        if self.location.vertical_zone is None:
            raise ValueError("принятый элемент должен иметь vertical_zone")
        return self
