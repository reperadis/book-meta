"""review.md: заглушка tracer bullet. TODO: формулы с needs_review, их кропы и проблемы проверок."""
from __future__ import annotations

from pathlib import Path

from book_meta.models.document import BookDocument


def write_review(doc: BookDocument, out_dir: str | Path) -> Path:
    """Собрать review.md по элементам с `needs_review`; пока заглушка (architecture §3.3)."""
    # TODO
    raise NotImplementedError("TODO: review.md для элементов с needs_review")
