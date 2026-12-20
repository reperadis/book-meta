"""Контракт LayoutAdapter; Region/RegionKind живут в нейтральном слое `book_meta.ir`."""
from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Protocol

# Совместимость импортов: определения перенесены в нейтральный IR-слой.
from book_meta.ir import TEXT_LIKE, Region, RegionKind


class LayoutAdapter(Protocol):
    """Контракт detection: страницы -> регионы (architecture §5.2).

    `source_path` нужен path-based адаптерам вроде PaddleLayout; IRLayout его игнорирует,
    потому что регионы уже сохранены в BookIR.
    """

    def regions(
        self,
        source_path: str | Path | None = None,
        pages: Iterable[int] | None = None,
    ) -> list[Region]:
        """Вернуть регионы выбранных страниц (None — все) в координатах 0..1."""
        ...


__all__ = ["LayoutAdapter", "Region", "RegionKind", "TEXT_LIKE"]
