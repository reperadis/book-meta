"""Первый шаг `open`: определить формат и описать файл. Про содержимое книги ничего не знает."""
from __future__ import annotations

import hashlib
from pathlib import Path

FORMATS = {
    ".pdf": "pdf",
    ".epub": "epub",
    ".djvu": "djvu",
    ".djv": "djvu"
}


def detect_format(path: str | Path) -> str:
    """Определяет формат книги по расширению файла и возвращает `"pdf"`, `"epub"` или `"djvu"`."""
    # TODO: проверять magic bytes, а не только расширение.
    extension = Path(path).suffix.lower()
    if extension not in FORMATS:
        supported = ", ".join(sorted(FORMATS))
        raise ValueError(f"Неизвестный формат {extension!r}; поддерживаются: {supported}")
    return FORMATS[extension]


def source_info(path: str | Path) -> dict:
    """`BookDocument.source`: {"file", "sha256", "format", "size"}."""
    book_path = Path(path)
    digest = hashlib.sha256()
    with book_path.open("rb") as file:
        for chunk in iter(lambda: file.read(1 << 20), b""):
            digest.update(chunk)
    return {
        "file": book_path.name,
        "sha256": digest.hexdigest(),
        "format": detect_format(book_path),
        "size": book_path.stat().st_size,
    }
