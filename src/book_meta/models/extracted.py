"""Результат стадии extract: всё, что извлекли из BookIR. Остальные поля добавляются по мере появления extractors."""
from __future__ import annotations

from dataclasses import dataclass, field

from book_meta.models.formula import Formula


@dataclass
class Extracted:
    """Промежуточный контейнер стадии extract до сборки в `BookDocument` (architecture §4).

    Сюда складываются доменные объекты от всех extractors; `assemble` только раскладывает их
    по полям документа и не выполняет распознавание.
    """
    formulas: list[Formula] = field(default_factory=list)
    # TODO: figures, tables, bibliography, references, toc
