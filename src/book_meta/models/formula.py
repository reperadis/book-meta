"""Итоговое представление распознанной формулы в ``BookDocument`` (domain-model §8)."""

from __future__ import annotations

from enum import StrEnum

from pydantic import Field, field_validator

from book_meta.models.diagnostics import RecognitionDiagnostics
from book_meta.models.element import LocatedElement
from book_meta.models.mathml import validate_mathml


class MathMLSource(StrEnum):
    """Откуда получен MathML формулы."""

    NATIVE = "native"
    MATHML_NATIVE = "native"  # совместимый алиас старого FormulaSource
    TEX_ANNOTATION = "tex_annotation"
    PDF_TEXT = "pdf_text"
    IMAGE_MODEL = "image_model"
    MANUAL = "manual"


class Formula(LocatedElement):
    """Полная доменная формула: LocatedElement + MathML + LaTeX + источник MathML."""

    mathml: str
    latex: str | None = None
    mathml_source: MathMLSource
    diagnostics: RecognitionDiagnostics | None = None

    @field_validator("mathml")
    @classmethod
    def _check_mathml(cls, value: str) -> str:
        """Проверить, что значение является валидным MathML с непустым выражением."""
        return validate_mathml(value)

    @field_validator("latex")
    @classmethod
    def _normalize_latex(cls, value: str | None) -> str | None:
        """Пустой LaTeX не храним; пробелы по краям убираем."""
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None
