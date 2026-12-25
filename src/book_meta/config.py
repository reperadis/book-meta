"""Настройки прогона. Всё, что приходит из CLI, собирается здесь."""
from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

from book_meta.utils.paddle_runtime import PaddleSettings


class Config(BaseModel):
    """Настройки одного прогона сборки `BookDocument`."""

    paddle: PaddleSettings = Field(default_factory=PaddleSettings)
    layout: str = "paddle"                 # LayoutAdapter: пока только paddle
    formula_recognizer: str = "paddle"     # см. extractors/formulas/recognizers
    renderer: str = "auto"                 # auto | pymupdf | pdfium
    pages: str | None = None               # '5-9', '1,4,7-8' (с единицы); None = вся книга
    include_inline: bool = False           # не применять правило drop_inline_formulas
    out_dir: Path = Path("out")
