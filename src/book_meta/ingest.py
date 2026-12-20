"""Первый шаг `open`: проверить файл книги и определить её формат."""
from __future__ import annotations

from pathlib import Path

from book_meta.models.book_file import SUPPORTED_FORMATS, BookFile, SourceInfo

# Оставлено для совместимости с существующими импортами.
FORMATS = SUPPORTED_FORMATS


def detect_format(path: str | Path) -> str:
    """Определить формат книги по расширению.

    Проверяет, что файл существует и его расширение поддерживается.

    Returns:
        ``"pdf"``, ``"epub"`` или ``"djvu"``.

    Raises:
        ValueError: Файл не найден, не является файлом или расширение
            не поддерживается (Pydantic оборачивает это в ``ValidationError``).
    """
    return BookFile(path=path).format


def source_info(path: str | Path) -> SourceInfo:
    """Описать файл для ``BookDocument.source``: имя, SHA-256, формат и размер."""
    return BookFile(path=path).source_info()
