"""Каскад формул: дешёвые источники -> проверка -> модель по картинке (design §3.3, formulas.md §2).

В tracer bullet работает только последняя ветка (модель по картинке). Дешёвые ветки - заглушки: они
видны в коде и всегда возвращают None, поэтому блок уходит в очередь модели. Модель вызывается
одним batch на всю книгу.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

from book_meta.config import Config
from book_meta.extractors.formulas.image_model import FormulaCandidate, recognize_formulas
from book_meta.extractors.formulas.ir_layout import IRLayout
from book_meta.extractors.formulas.numbering import extract_tag_from_latex
from book_meta.extractors.formulas.recognizers import get_recognizer
from book_meta.ir import Block, BlockKind, BookIR
from book_meta.models.formula import Formula, FormulaSource
from book_meta.models.location import Rect
from book_meta.models.provenance import Provenance
from book_meta.readers.base import BookSource
from book_meta.utils.render import get_renderer

log = logging.getLogger(__name__)


@dataclass
class RawFormula:
    """Результат дешёвого источника формулы (аннотация/MathML/текстовый слой) до проверки."""

    latex: str
    source: FormulaSource


# --- Проход 1: дешёвые источники, по одному блоку. Кандидат принимается только после latex_check. ---

def from_tex_annotation(block: Block) -> RawFormula | None:
    """Достаёт LaTeX из TeX-аннотации EPUB (`<annotation>`, `alt` или `data-tex`); пока заглушка."""
    # TODO: TeX-аннотация / alt / data-tex (EPUB). Заготовка: mathml_parser.extract_latex_from_mathml.
    return None


def from_mathml(block: Block) -> RawFormula | None:
    """Конвертирует MathML блока в LaTeX через pandoc; пока заглушка."""
    # TODO: MathML -> LaTeX через pandoc, затем latex_check.
    return None


def from_pdf_text_layer(block: Block) -> RawFormula | None:
    """Пытается восстановить LaTeX из текстового слоя PDF внутри bbox; пока заглушка."""
    # TODO: восстановить LaTeX из block.raw["text_layer"], затем latex_check.
    return None


CHEAP_SOURCES = (from_tex_annotation, from_mathml, from_pdf_text_layer)


def _bbox_key(page: int, rect: Rect) -> tuple[int, float, float, float, float]:
    """Строит ключ для сопоставления региона из модели с блоком IR (page + округлённый bbox)."""
    return page, round(rect.x0, 6), round(rect.y0, 6), round(rect.x1, 6), round(rect.y1, 6)


def _to_formula(candidate: FormulaCandidate, block: Block, n: int, model_name: str) -> Formula:
    """Превращает проверенного `FormulaCandidate` и его блок в доменную `Formula`."""
    # \tag{..} модель обычно кладёт в LaTeX; правило strip_tag его вырезает, номер берём из сырого вывода.
    # TODO: Уверен есть более красивый способ брать номер формулы, но нужно подумать
    _, tag = extract_tag_from_latex(candidate.raw_latex)
    return Formula(
        id=f"eq_{n:04d}",
        kind="display",
        latex=candidate.latex or None,
        number=tag,
        number_raw=f"({tag})" if tag else None,
        source=FormulaSource.IMAGE_MODEL,
        location=block.loc.model_copy(update={"order": n}),
        prov=Provenance(
            extractor="formula.image_model",
            method="model",
            confidence=candidate.confidence,
            version=model_name,
            needs_review=bool(candidate.issues),
        ),
    )


def _match_candidates(
    queue: list[Block],
    candidates: list[FormulaCandidate],
) -> list[tuple[Block, FormulaCandidate]]:
    """Сопоставляет кандидатов модели с блоками `MATH` по странице и bbox и сортирует по порядку чтения."""
    by_bbox = {_bbox_key(b.loc.page.page_index, b.loc.page.bbox): b for b in queue}
    matched: list[tuple[Block, FormulaCandidate]] = []
    for candidate in candidates:
        block = by_bbox.get(_bbox_key(candidate.page_index, candidate.bbox))
        if block is None:
            log.warning("кандидат на стр. %d не соответствует ни одному блоку MATH", candidate.page_index + 1)
            continue
        matched.append((block, candidate))
    matched.sort(key=lambda pair: pair[0].idx)
    return matched


def extract(ir: BookIR, source: BookSource, config: Config) -> list[Formula]:
    """Извлекает формулы из `BookIR`: дешёвые источники по блокам, затем модель одним batch."""
    math_blocks = [b for b in ir.blocks if b.kind == BlockKind.MATH]
    if not math_blocks:
        return []

    queue: list[Block] = []
    for block in math_blocks:
        for branch in CHEAP_SOURCES:
            if branch(block) is not None:
                # TODO
                raise NotImplementedError("TODO: RawFormula -> Formula для дешёвых источников")
        queue.append(block)

    # --- Проход 2: модель, одним batch. Регионы берём из IR, layout второй раз не запускаем. ---
    settings = config.paddle
    run = recognize_formulas(
        ir.source_path,
        layout=IRLayout(ir),
        recognizer=get_recognizer(config.formula_recognizer, settings),
        renderer=get_renderer(config.renderer),
        settings=settings,
        include_inline=config.include_inline,
    )

    matched = _match_candidates(queue, run.formulas)
    formulas = []
    for n, (block, candidate) in enumerate(matched, 1):
        if candidate.issues:
            log.warning("стр. %d, eq_%04d: %s", candidate.page_index + 1, n, "; ".join(candidate.issues))
        formulas.append(_to_formula(candidate, block, n, settings.formula_model))
    return formulas
