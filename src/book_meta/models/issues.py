"""Структурированные диагностические сообщения (domain-model §4.2)."""
from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from book_meta.models.location import Location
from book_meta.models.provenance import Provenance


class IssueSeverity(StrEnum):
    """Уровень важности issue."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class ExtractionIssue(BaseModel):
    """Одна диагностическая запись стадии extract/assemble.

    Логи не заменяют issues: предупреждения и отброшенные кандидаты сохраняются здесь
    с кодом, стадией, объектом, Location и provenance.
    """

    model_config = ConfigDict(extra="forbid")

    code: str
    stage: str
    severity: IssueSeverity = IssueSeverity.WARNING
    message: str
    object_id: str | None = None
    location: Location | None = None
    provenance: Provenance | None = None
    details: dict[str, JsonValue] = Field(default_factory=dict)
