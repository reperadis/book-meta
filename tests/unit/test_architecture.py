"""Проверки направления зависимостей между слоями (architecture §12, P1)."""
from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "book_meta"


def imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return modules


def test_rules_do_not_import_readers_or_extractors():
    for path in (SRC / "rules").glob("*.py"):
        mods = imported_modules(path)
        assert not any(m.startswith("book_meta.readers") for m in mods), (path, mods)
        assert not any(m.startswith("book_meta.extractors") for m in mods), (path, mods)


def test_models_do_not_import_ir_readers_or_extractors():
    for path in (SRC / "models").glob("*.py"):
        mods = imported_modules(path)
        assert not any(m.startswith("book_meta.ir") for m in mods), (path, mods)
        assert not any(m.startswith("book_meta.readers") for m in mods), (path, mods)
        assert not any(m.startswith("book_meta.extractors") for m in mods), (path, mods)


def test_ir_does_not_import_readers_or_extractors():
    mods = imported_modules(SRC / "ir.py")
    assert not any(m.startswith("book_meta.readers") for m in mods), mods
    assert not any(m.startswith("book_meta.extractors") for m in mods), mods


def test_region_and_toc_types_live_in_neutral_layers():
    from book_meta import ir
    from book_meta.models.document import BookDocument
    from book_meta.models.toc import TocNode
    from book_meta.readers import layout_base

    assert ir.Region is layout_base.Region
    assert ir.RegionKind is layout_base.RegionKind
    assert ir.TocNode is TocNode
    assert "ir" not in BookDocument.__module__.split(".")
