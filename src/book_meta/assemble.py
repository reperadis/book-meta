"""BookIR + Extracted -> BookDocument. Распознавания здесь нет."""
from __future__ import annotations

from book_meta.ir import BlockKind, BookIR
from book_meta.models.bibliography import BibRecord
from book_meta.models.book_file import SourceInfo
from book_meta.models.document import BookDocument
from book_meta.models.extracted import Extracted


def assemble(ir: BookIR, extracted: Extracted, source_info: SourceInfo) -> BookDocument:
    """Стадия assemble: собрать `BookIR` и результаты extract в `BookDocument`.

    Распознавания здесь нет — только раскладка по полям и счётчики. `book_id`
    стабилен и берётся из sha256 файла, чтобы экспорты одной книги были связаны.
    """
    book_id = source_info.sha256[:12]
    n_math = sum(1 for b in ir.blocks if b.kind == BlockKind.MATH)
    warnings = [f"{issue.code}: {issue.message}" for issue in extracted.issues]
    return BookDocument(
        book_id=book_id,
        source=source_info,
        bibliography=extracted.bibliography or BibRecord(cite_key=f"book_{book_id}"),
        formulas=extracted.formulas,
        figures=extracted.figures,
        tables=extracted.tables,
        covers=extracted.covers,
        toc=ir.toc,
        issues=extracted.issues,
        stats={
            "n_pages": ir.n_pages,
            "blocks": len(ir.blocks),
            "math_blocks": n_math,
            "formulas": len(extracted.formulas),
            "issues": len(extracted.issues),
        },
        warnings=warnings,
    )
