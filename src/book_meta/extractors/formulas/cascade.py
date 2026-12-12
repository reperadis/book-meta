"""Каскад формул: дешёвые источники -> проверка -> модель по картинке (architecture §3.3, formulas.md §2).

В tracer bullet работает только последняя ветка (модель по картинке). Дешёвые ветки - заглушки: они
видны в коде и всегда возвращают None, поэтому блок уходит в очередь модели. Модель вызывается
одним batch на всю книгу.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import StrEnum

from book_meta.config import Config
from book_meta.extractors.formulas.image_model import FormulaCandidate, recognize_formulas
from book_meta.extractors.formulas.ir_layout import IRLayout
from book_meta.extractors.formulas.numbering import extract_tag_from_latex
from book_meta.extractors.formulas.recognizers import get_recognizer
from book_meta.ir import Block, BlockKind, BookIR
from book_meta.models.formula import Formula
from book_meta.models.location import Rect
from book_meta.readers.base import BookSource
from book_meta.utils.mathml import latex_to_mathml
from book_meta.utils.render import get_renderer

log = logging.getLogger(__name__)


class FormulaSource(StrEnum):
    """Источник LaTeX для промежуточного кандидата; в итоговую `Formula` не входит."""

    MATHML_NATIVE = "mathml_native"
    TEX_ANNOTATION = "tex_annotation"
    IMAGE_MODEL = "image_model"
    MANUAL = "manual"


@dataclass
class RawFormula:
    """LaTeX, полученный из дешёвого источника, ещё до превращения в доменную `Formula`."""
    latex: str
    source: FormulaSource


# --- Проход 1: дешёвые источники, по одному блоку. Кандидат принимается только после latex_check. ---

def from_tex_annotation(block: Block) -> RawFormula | None:
    """Ветка 1 каскада: явная TeX-аннотация / `alt` / `data-tex` (EPUB).

    Самый дешёвый и надёжный источник (architecture §3.3). None — если аннотации нет.
    """
    # TODO: TeX-аннотация / alt / data-tex (EPUB). Заготовка: mathml_parser.extract_latex_from_mathml.
    return None


def from_mathml(block: Block) -> RawFormula | None:
    """Ветка 2 каскада: встроенный MathML -> LaTeX (через pandoc), затем `latex_check`."""
    # TODO: MathML -> LaTeX через pandoc, затем latex_check.
    return None


def from_pdf_text_layer(block: Block) -> RawFormula | None:
    """Ветка 3 каскада: восстановить LaTeX из текстового слоя PDF (`raw["text_layer"]`).

    Работает только для born-digital страниц; затем результат проходит `latex_check`.
    """
    # TODO: восстановить LaTeX из block.raw["text_layer"], затем latex_check.
    return None


# Порядок веток = порядок дешевизны: не прошедшая проверку ветка уступает следующей (architecture §3.3).
CHEAP_SOURCES = (from_tex_annotation, from_mathml, from_pdf_text_layer)


def _bbox_key(page: int, r: Rect) -> tuple[int, float, float, float, float]:
    """Ключ сопоставления кандидата модели с блоком `MATH`: страница + bbox (с округлением)."""
    return page, round(r.x0, 6), round(r.y0, 6), round(r.x1, 6), round(r.y1, 6)


def _to_formula(c: FormulaCandidate, block: Block) -> Formula:
    """Превратить кандидата модели в итоговую `Formula` с MathML.

    Номер берётся из ``\\tag{...}`` в сыром ответе модели: правило ``strip_tag``
    уже удалило его из ``c.latex``. Название пока не извлекается — его определит
    отдельный шаг по контексту вокруг формулы.
    """
    _, tag = extract_tag_from_latex(c.raw_latex)
    page_anchor = block.loc.page
    if page_anchor is None or page_anchor.page_index is None:
        raise ValueError("у формулы должна быть страница")
    return Formula(
        page=page_anchor.page_index + 1,
        mathml=latex_to_mathml(c.latex),
        number=tag,
    )


def extract(ir: BookIR, source: BookSource, config: Config) -> list[Formula]:
    """Извлечь все формулы книги: сначала дешёвые источники по блокам, затем один batch модели.

    Регионы берутся из IR, поэтому layout второй раз не запускается. Возвращает формулы в порядке
    блоков; проблемы распознавания пишутся в лог (architecture §3.3, §4).
    """
    math_blocks = [b for b in ir.blocks if b.kind == BlockKind.MATH]
    if not math_blocks:
        return []

    queue: list[Block] = []
    for b in math_blocks:
        for branch in CHEAP_SOURCES:
            if branch(b) is not None:
                # TODO
                raise NotImplementedError("TODO: RawFormula -> Formula для дешёвых источников")
        queue.append(b)

    # --- Проход 2: модель, одним batch. Регионы берём из IR, layout второй раз не запускаем. ---
    s = config.paddle
    run = recognize_formulas(
        ir.source_path,
        layout=IRLayout(ir),
        recognizer=get_recognizer(config.formula_recognizer, s),
        renderer=get_renderer(config.renderer),
        settings=s,
        include_inline=config.include_inline,
    )

    by_key = {_bbox_key(b.loc.page.page_index, b.loc.page.bbox): b for b in queue}
    matched: list[tuple[Block, FormulaCandidate]] = []
    for c in run.formulas:
        block = by_key.get(_bbox_key(c.page_index, c.bbox))
        if block is None:
            log.warning("кандидат на стр. %d не соответствует ни одному блоку MATH", c.page_index + 1)
            continue
        matched.append((block, c))
    matched.sort(key=lambda bc: bc[0].idx)

    formulas = []
    for block, c in matched:
        if c.issues:
            log.warning("стр. %d: %s", c.page_index + 1, "; ".join(c.issues))
        formulas.append(_to_formula(c, block))
    return formulas
