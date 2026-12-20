"""Проверяемые диагностические данные распознавания элементов."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class RuleHitDiagnostic(BaseModel):
    """Сериализуемый след правила без ссылки на concrete rules layer."""

    model_config = ConfigDict(extra="forbid")

    rule: str
    kind: str
    detail: str = ""
    error: bool = False


class RecognitionDiagnostics(BaseModel):
    """Данные recognition, которые не входят в итоговое значение, но нужны для review."""

    model_config = ConfigDict(extra="forbid")

    raw_latex: str | None = None
    layout_confidence: float | None = Field(default=None, ge=0, le=1)
    rule_hits: list[RuleHitDiagnostic] = Field(default_factory=list)
