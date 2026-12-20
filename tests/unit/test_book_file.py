"""Тесты Pydantic-модели `BookFile`: проверка полей и метаданные файла."""
from __future__ import annotations

import hashlib

import pytest
from pydantic import ValidationError

from book_meta.ingest import detect_format, source_info
from book_meta.models.book_file import BookFile, SourceInfo


def test_book_file_describes_valid_pdf(tmp_path):
    """Существующий PDF получает формат, имя, размер и SHA-256."""
    path = tmp_path / "book.PDF"
    path.write_bytes(b"%PDF-1.7 test")

    book = BookFile(path=path)

    assert book.path == path
    assert book.name == "book.PDF"
    assert book.extension == ".pdf"
    assert book.format == "pdf"
    assert book.size == len(b"%PDF-1.7 test")
    assert book.sha256() == hashlib.sha256(b"%PDF-1.7 test").hexdigest()


@pytest.mark.parametrize(
    ("name", "expected_format"),
    [
        ("book.epub", "epub"),
        ("book.djvu", "djvu"),
        ("book.djv", "djvu"),
    ],
)
def test_book_file_supports_all_formats(tmp_path, name, expected_format):
    """Поддерживаются EPUB, DjVu и альтернативное расширение .djv."""
    path = tmp_path / name
    path.write_bytes(b"x")

    assert BookFile(path=path).format == expected_format


def test_book_file_rejects_missing_file(tmp_path):
    """Отсутствующий файл отклоняется валидатором поля path."""
    with pytest.raises(ValidationError, match="не найден"):
        BookFile(path=tmp_path / "missing.pdf")


def test_book_file_rejects_directory(tmp_path):
    """Директория не считается файлом книги."""
    with pytest.raises(ValidationError, match="не является файлом"):
        BookFile(path=tmp_path)


def test_book_file_rejects_unsupported_extension(tmp_path):
    """Расширение вне PDF/EPUB/DjVu отклоняется с перечнем поддерживаемых."""
    path = tmp_path / "book.txt"
    path.write_text("not a book", encoding="utf-8")

    with pytest.raises(ValidationError, match="поддерживаются"):
        BookFile(path=path)


def test_book_file_rejects_file_without_extension(tmp_path):
    """Файл без расширения отклоняется."""
    path = tmp_path / "book"
    path.write_bytes(b"x")

    with pytest.raises(ValidationError, match="без расширения"):
        BookFile(path=path)


def test_book_file_rejects_wrong_explicit_format(tmp_path):
    """Если формат передан явно, он должен совпадать с расширением."""
    path = tmp_path / "book.pdf"
    path.write_bytes(b"x")

    with pytest.raises(ValidationError, match="Неизвестный формат"):
        BookFile(path=path, format="docx")


def test_book_file_rejects_wrong_explicit_size(tmp_path):
    """Если размер передан явно, он должен совпадать с файлом."""
    path = tmp_path / "book.pdf"
    path.write_bytes(b"abc")

    with pytest.raises(ValidationError, match="не совпадает"):
        BookFile(path=path, size=999)


def test_source_info_from_book_file(tmp_path):
    """`source_info` возвращает типизированный `SourceInfo` для BookDocument.source."""
    path = tmp_path / "book.epub"
    path.write_bytes(b"epub")

    info = BookFile(path=path).source_info()

    assert isinstance(info, SourceInfo)
    assert info.model_dump() == {
        "file": "book.epub",
        "sha256": hashlib.sha256(b"epub").hexdigest(),
        "format": "epub",
        "size": 4,
    }


def test_ingest_helpers_use_book_file(tmp_path):
    """Функции стадии open делегируют проверки классу `BookFile`."""
    path = tmp_path / "book.djvu"
    path.write_bytes(b"djvu")

    assert detect_format(path) == "djvu"
    assert source_info(path).format == "djvu"
