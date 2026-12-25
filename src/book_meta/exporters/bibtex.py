"""BibTeX: заглушка tracer bullet."""
from __future__ import annotations

from pathlib import Path

from book_meta.models.document import BookDocument


def write_bibtex(doc: BookDocument, out_dir: str | Path) -> Path:
    """TODO: сериализовать `BookDocument.bibliography` в BibTeX; пока заглушка."""
    # TODO
    raise NotImplementedError("TODO: экспорт BibTeX из BookDocument.bibliography")
