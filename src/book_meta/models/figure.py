"""Модель извлечённого рисунка/схемы/диаграммы (domain-model §9.1)."""
from enum import StrEnum

from pydantic import Field

from book_meta.models.element import LocatedElement


class SemanticKind(StrEnum):
    """Смысловой вид визуального элемента."""

    ILLUSTRATION = "illustration"
    SCHEME = "scheme"
    CHART = "chart"
    OTHER = "other"


class MediaKind(StrEnum):
    """Технический носитель изображения."""

    RASTER = "raster"
    VECTOR = "vector"
    MIXED = "mixed"


class Figure(LocatedElement):
    """Извлечённый рисунок: смысловой/технический вид, подпись, ассеты и место в книге."""

    semantic_kind: SemanticKind = SemanticKind.ILLUSTRATION
    media_kind: MediaKind = MediaKind.RASTER
    alt_text: str | None = None
    width_px: int | None = Field(default=None, ge=0)
    height_px: int | None = Field(default=None, ge=0)
