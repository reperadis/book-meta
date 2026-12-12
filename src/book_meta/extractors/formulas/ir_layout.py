"""LayoutAdapter поверх готового BookIR: отдаёт регионы, которые reader уже сохранил в `block.raw["region"]`.

Нужен, чтобы `image_model.recognize_formulas` не гонял layout-модель второй раз.
"""
from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from book_meta.ir import BookIR
from book_meta.readers.layout_base import Region


class IRLayout:
    """LayoutAdapter поверх готового `BookIR`: отдаёт регионы, сохранённые reader-ом.

    Нужен, чтобы `image_model.recognize_formulas` не запускал layout-модель второй раз.
    """
    name = "ir"

    def __init__(self, ir: BookIR):
        """Собрать регионы из `block.raw["region"]` один раз при создании."""
        self._regions = [Region.model_validate(b.raw["region"]) for b in ir.blocks if "region" in b.raw]

    def regions(self, pdf_path: str | Path, pages: Iterable[int] | None = None) -> list[Region]:
        """Вернуть сохранённые регионы, при необходимости только для выбранных страниц."""
        if pages is None:
            return list(self._regions)
        wanted = set(pages)
        return [r for r in self._regions if r.page_index in wanted]
