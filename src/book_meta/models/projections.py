"""Явные export projections, не заменяющие полную доменную модель (domain-model §13)."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from book_meta.models.formula import Formula


class SimpleFormulaProjection(BaseModel):
    """Компактная четырёхполевая проекция Formula для потребителей старого JSON-контракта."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = None
    page: int
    mathml: str
    number: str | None = None

    @classmethod
    def from_formula(cls, formula: Formula) -> "SimpleFormulaProjection":
        """Построить проекцию из полной доменной Formula; страница обязана существовать."""
        page = formula.location.page
        if page is None:
            raise ValueError("у формулы нет page anchor")
        return cls(
            title=formula.title,
            page=page.page_number,
            mathml=formula.mathml,
            number=formula.number,
        )
