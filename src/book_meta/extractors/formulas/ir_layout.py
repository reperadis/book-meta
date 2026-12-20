"""LayoutAdapter поверх готового BookIR: отдаёт регионы, которые reader уже сохранил в `block.raw["region"]`."""
from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from book_meta.ir import Block, BookIR, Region


class IRLayout:
    """LayoutAdapter поверх готового `BookIR`: отдаёт регионы, сохранённые reader-ом.

    Нужен, чтобы `image_model.recognize_formulas` не запускал layout-модель второй раз.
    """

    name = "ir"

    def __init__(self, ir: BookIR, blocks: Iterable[Block] | None = None):
        """Собрать регионы выбранных блоков один раз при создании."""
        selected = ir.blocks if blocks is None else blocks
        self._regions = [Region.model_validate(b.raw["region"]) for b in selected if "region" in b.raw]

    def regions(
        self,
        source_path: str | Path | None = None,
        pages: Iterable[int] | None = None,
    ) -> list[Region]:
        """Вернуть сохранённые регионы, при необходимости только для выбранных страниц."""
        if pages is None:
            return list(self._regions)
        wanted = set(pages)
        return [r for r in self._regions if r.page_index in wanted]
