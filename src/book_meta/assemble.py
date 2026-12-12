"""BookIR + Extracted -> BookDocument. Распознавания здесь нет."""
from __future__ import annotations

from book_meta.ir import BlockKind, BookIR
from book_meta.models.bibliography import BibRecord
from book_meta.models.document import BookDocument
from book_meta.models.extracted import Extracted


def assemble(ir: BookIR, extracted: Extracted, source_info: dict) -> BookDocument:
    """Стадия assemble: собрать `BookIR` и результаты extract в `BookDocument` (architecture §4).

    Распознавания здесь нет — только раскладка по полям, счётчики и предупреждения. `book_id`
    стабилен и берётся из sha256 файла, чтобы экспорты одной книги были связаны.
    """
    book_id = source_info["sha256"][:12]
    n_math = sum(1 for b in ir.blocks if b.kind == BlockKind.MATH)
    review = [f for f in extracted.formulas if f.prov.needs_review]
    return BookDocument(
        book_id=book_id,
        source=source_info,
        bibliography=BibRecord(cite_key=f"book_{book_id}"),  # TODO: издательские данные (architecture §5.2)
        formulas=extracted.formulas,
        toc=ir.toc,                                          # TODO: пока пустое
        stats={
            "n_pages": ir.n_pages, "blocks": len(ir.blocks), "math_blocks": n_math,
            "formulas": len(extracted.formulas), "needs_review": len(review),
        },
        warnings=[f"{f.id}: needs_review (стр. {f.location.page.page_index + 1})" for f in review],
    )
