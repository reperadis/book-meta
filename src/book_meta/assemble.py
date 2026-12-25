"""BookIR + Extracted -> BookDocument. Распознавания здесь нет."""
from __future__ import annotations

from book_meta.ir import BlockKind, BookIR
from book_meta.models.bibliography import BibRecord
from book_meta.models.document import BookDocument
from book_meta.models.extracted import Extracted


def assemble(ir: BookIR, extracted: Extracted, source_info: dict) -> BookDocument:
    """Собирает `BookDocument` из `BookIR`, результатов extract и метаданных исходного файла."""
    book_id = source_info["sha256"][:12]
    math_blocks = sum(1 for block in ir.blocks if block.kind == BlockKind.MATH)
    needs_review = [formula for formula in extracted.formulas if formula.prov.needs_review]

    return BookDocument(
        book_id=book_id,
        source=source_info,
        bibliography=BibRecord(cite_key=f"book_{book_id}"),  # TODO: издательские данные (architecture §5.2)
        formulas=extracted.formulas,
        toc=ir.toc,                                          # TODO: пока пустое
        stats={
            "n_pages": ir.n_pages,
            "blocks": len(ir.blocks),
            "math_blocks": math_blocks,
            "formulas": len(extracted.formulas),
            "needs_review": len(needs_review),
        },
        warnings=[
            f"{formula.id}: needs_review (стр. {formula.location.page.page_index + 1})"
            for formula in needs_review
        ],
    )
