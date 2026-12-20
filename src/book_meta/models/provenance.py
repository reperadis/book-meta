"""Происхождение значения: кто, как и насколько уверенно его получил (domain-model §4.1)."""
from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class ProvenanceMethod(StrEnum):
    """Стабильные методы получения значения (domain-model §4.1)."""

    CONTAINER_META = "container_meta"
    MATHML_NATIVE = "mathml_native"
    TEX_ANNOTATION = "tex_annotation"
    PDF_TEXT = "pdf_text"
    OCR = "ocr"
    IMAGE_MODEL = "image_model"
    MODEL = "model"  # legacy alias; новые extractors используют image_model
    HEURISTIC = "heuristic"
    ONLINE = "online"
    MANUAL = "manual"


class Provenance(BaseModel):
    """Паспорт результата распознавания.

    Нужен, чтобы отличить детерминированный источник от модельного, показать уверенность и отправить
    сомнительные значения на ревью (`needs_review`), не теряя их.
    """

    model_config = ConfigDict(extra="forbid")

    extractor: str
    method: ProvenanceMethod
    version: str | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)
    needs_review: bool = False
    evidence_location: str | None = None
    provider: str | None = None
    source_query: str | None = None
    fetched_at: datetime | None = None
