"""Модель обложки книги (domain-model §9.3)."""
from enum import StrEnum

from book_meta.models.element import LocatedElement


class CoverKind(StrEnum):
    """Вид обложки."""

    FRONT = "front"
    BACK = "back"
    OTHER = "other"


class Cover(LocatedElement):
    """Обложка с asset/preview и Location."""

    cover_kind: CoverKind = CoverKind.FRONT
