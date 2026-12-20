"""Тесты ingest: формат и типизированное описание источника."""
from __future__ import annotations

import hashlib

import pytest
from pydantic import ValidationError

from book_meta.ingest import detect_format, source_info
from book_meta.models.book_file import SourceInfo


@pytest.mark.parametrize(
    ("name", "fmt"),
    [("a.pdf", "pdf"), ("a.epub", "epub"), ("a.djvu", "djvu"), ("a.djv", "djvu")],
)
def test_detect_format_and_source_info(tmp_path, name, fmt):
    path = tmp_path / name
    path.write_bytes(b"book-bytes")

    assert detect_format(path) == fmt
    info = source_info(path)
    assert isinstance(info, SourceInfo)
    assert info.format == fmt
    assert info.file == name
    assert info.size == len(b"book-bytes")
    assert info.sha256 == hashlib.sha256(b"book-bytes").hexdigest()


def test_detect_format_rejects_unknown_extension(tmp_path):
    path = tmp_path / "book.bin"
    path.write_bytes(b"book-bytes")

    with pytest.raises(ValidationError):
        detect_format(path)
