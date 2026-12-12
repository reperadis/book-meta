"""Происхождение значения: кто, как и насколько уверенно его получил (architecture §3.1)."""
from pydantic import BaseModel


class Provenance(BaseModel):
    """Паспорт результата распознавания.

    Нужен, чтобы отличить детерминированный источник от модельного, показать уверенность и отправить
    сомнительные значения на ревью (`needs_review`), не теряя их.
    """
    extractor: str                     # "formula.mathml", "formula.docling", "bib.imprint_regex"
    method: str                        # "mathml_native" | "tex_annotation" | "model" | "heuristic" | "container_meta"
    confidence: float = 1.0            # 0..1
    version: str | None = None         # версия модели/экстрактора
    needs_review: bool = False