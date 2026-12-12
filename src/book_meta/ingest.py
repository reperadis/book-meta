"""Первый шаг `open`: определить формат и описать файл. Про содержимое книги ничего не знает."""
from __future__ import annotations

import hashlib
from pathlib import Path

FORMATS = {".pdf": "pdf", ".epub": "epub", ".djvu": "djvu", ".djv": "djvu"}


def detect_format(path: str | Path) -> str:
    """Определить формат книги по расширению; вернуть "pdf" | "epub" | "djvu"."""
    # TODO: проверять magic bytes, а не только расширение.
    ext = Path(path).suffix.lower()
    if ext not in FORMATS:
        raise ValueError(f"Неизвестный формат {ext!r}; поддерживаются: {', '.join(sorted(FORMATS))}")
    return FORMATS[ext]


def source_info(path: str | Path) -> dict:
    """`BookDocument.source`: {"file", "sha256", "format", "size"}."""
    p = Path(path)
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return {"file": p.name, "sha256": h.hexdigest(), "format": detect_format(p), "size": p.stat().st_size}
