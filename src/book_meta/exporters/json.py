"""book.json (итог) и ir.json (отладка: блоки и их текст)."""
from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel

from book_meta.ir import BookIR
from book_meta.models.document import BookDocument


def _write_model_json(model: BaseModel, out_dir: str | Path, filename: str) -> Path:
    """Создаёт `out_dir` при необходимости и пишет Pydantic-модель в JSON с отступами."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / filename
    path.write_text(model.model_dump_json(indent=2), encoding="utf-8")
    return path


def write_book_json(doc: BookDocument, out_dir: str | Path) -> Path:
    """Записывает итоговый `BookDocument` в `<out_dir>/book.json` и возвращает путь."""
    return _write_model_json(doc, out_dir, "book.json")


def write_ir_json(ir: BookIR, out_dir: str | Path) -> Path:
    """Записывает отладочный `BookIR` в `<out_dir>/ir.json` и возвращает путь."""
    return _write_model_json(ir, out_dir, "ir.json")
