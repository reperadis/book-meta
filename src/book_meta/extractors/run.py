"""Стадия extract: BookIR + источник -> Extracted."""
from __future__ import annotations

from book_meta.config import Config
from book_meta.extractors.formulas import cascade
from book_meta.ir import BookIR
from book_meta.models.extracted import Extracted
from book_meta.readers.base import BookSource


def extract_all(ir: BookIR, source: BookSource, config: Config) -> Extracted:
    """Стадия extract: прогнать все распознаватели над `BookIR` и собрать результаты.

    `source` даёт доступ к evidence (кропы, ассеты), `config` — выбор моделей; файл заново не
    открывается, финальные экспорты здесь не формируются (architecture §4).
    """
    return Extracted(
        formulas=cascade.extract(ir, source, config),
        # TODO: figures, tables, bibliography, references
    )
