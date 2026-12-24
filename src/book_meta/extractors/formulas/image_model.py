"""Шаг 4 каскада формул: PDF -> регионы -> кропы -> модель -> LaTeX -> эвристики.

Здесь только «модельная» часть. Остальное - TODO, делается в cascade.py / numbering.py:
  * превращение `FormulaCandidate` в `Formula` (models/formula.py: Location, Provenance, id, source=IMAGE_MODEL);
  * номер формулы: регионы `formula_number` (их отдаёт layout) + поиск спанов справа;
  * название и контекст формулы (titles.py);
  * MathML / TeX-аннотация и сверка с ними (шаги 1–2 каскада, EPUB);
  * валидация LaTeX через pylatexenc и `needs_review` -> review.md.
"""
from __future__ import annotations

import io
import logging
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

from book_meta.extractors.formulas.recognizers import FormulaRecognizer, recognize_many
from book_meta.models.location import Rect
from book_meta.readers.layout_base import LayoutAdapter, Region, RegionKind
from book_meta.rules import LatexContext, PageContext, RuleHit, RuleSet, default_rules
from book_meta.rules.latex import confidence_from_issues
from book_meta.utils.paddle_runtime import PaddleSettings
from book_meta.utils.render import PageRenderer

log = logging.getLogger(__name__)


@dataclass
class FormulaCandidate:
    """Сырой и проверенный результат модели для одной формулы до превращения в `Formula`."""

    page_index: int
    bbox: Rect                       # нормированный bbox региона (без полей кропа)
    latex: str                       # после правил
    raw_latex: str                   # как выдала модель
    confidence: float                # оценка по проверкам (модель своей не даёт)
    layout_confidence: float
    issues: list[str]                # что не понравилось проверкам; непусто => на ревью
    hits: list[RuleHit]              # сработавшие правила над LaTeX
    png: bytes = field(repr=False, default=b"")


@dataclass
class ModelRun:
    """Итог модельного прохода по книге: формулы-кандидаты и следы правил над регионами."""

    formulas: list[FormulaCandidate]
    region_hits: dict[int, list[RuleHit]]  # страница -> сработавшие правила над регионами (там же, что и кого убрали)


def crop_png(img: Image.Image, rect: Rect, pad_px: int) -> tuple[bytes, tuple[int, int]] | None:
    """Вырезает область `rect` из страницы с полями `pad_px` и кодирует её в PNG.

    Возвращает `(png_bytes, (width, height))`; если после применения полей кроп получился
    меньше 2 пикселей хотя бы по одной стороне — `None`.
    """
    width, height = img.size
    x0 = max(0, int(rect.x0 * width) - pad_px)
    y0 = max(0, int(rect.y0 * height) - pad_px)
    x1 = min(width, int(rect.x1 * width) + pad_px)
    y1 = min(height, int(rect.y1 * height) + pad_px)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return None

    crop = img.crop((x0, y0, x1, y1))
    buffer = io.BytesIO()
    crop.save(buffer, format="PNG")
    return buffer.getvalue(), crop.size


def _formula_for_region(
    region: Region,
    page_index: int,
    png_and_size: tuple[bytes, tuple[int, int]],
    raw_latex: str,
    rules: RuleSet,
) -> FormulaCandidate:
    """Превращает результат модели для одного региона в проверенный `FormulaCandidate`.

    Берет PNG-кроп и его размеры (они передаются в `LatexContext`, чтобы правила могли
    учитывать масштаб), прогоняет сырой LaTeX через `latex_rule`, затем через `latex_check`
    и собирает `FormulaCandidate` с оценкой `confidence` по найденным проблемам.
    """
    png, (width, height) = png_and_size
    ctx = LatexContext(width_px=width, height_px=height, region=region)
    latex, hits = rules.apply_latex(raw_latex, ctx)
    issues = rules.check_latex(latex, ctx)
    return FormulaCandidate(
        page_index=page_index,
        bbox=region.bbox,
        latex=latex,
        raw_latex=raw_latex,
        confidence=confidence_from_issues(issues),
        layout_confidence=region.confidence,
        issues=issues,
        hits=hits,
        png=png,
    )


def recognize_formulas(
    pdf_path: str | Path,
    *,
    layout: LayoutAdapter,
    recognizer: FormulaRecognizer,
    renderer: PageRenderer,
    settings: PaddleSettings | None = None,
    rules: RuleSet | None = None,
    include_inline: bool = False,
    pages: Iterable[int] | None = None,
    progress: Callable[[int, int], None] | None = None,
) -> ModelRun:
    """Распознаёт выключные формулы PDF: регионы -> кропы -> модель -> LaTeX -> проверки.

    Регионы берутся у `layout` (это может быть `PaddleLayout` или `IRLayout` поверх готового IR).
    Для каждой страницы с формулами: применяет `region_rule`, рендерит страницу один раз в
    `formula_dpi`, вырезает кропы, отправляет их одним batch в `recognizer`, а затем прогоняет
    ответы через `latex_rule` и `latex_check`. `include_inline=True` отключает правило
    `drop_inline_formulas`. `progress` вызывается как `progress(номер_страницы, всего_страниц)`.
    """
    settings = settings or PaddleSettings()
    if rules is None:
        disabled = ["drop_inline_formulas"] if include_inline else []
        rules = default_rules(disabled=disabled)

    regions_by_page: dict[int, list[Region]] = defaultdict(list)
    for region in layout.regions(pdf_path, pages):
        regions_by_page[region.page_index].append(region)

    formulas: list[FormulaCandidate] = []
    region_hits: dict[int, list[RuleHit]] = {}
    total_pages = len(regions_by_page)

    for n, (page_index, raw_regions) in enumerate(sorted(regions_by_page.items()), 1):
        regions, hits = rules.apply_regions(raw_regions, PageContext(page_index, raw_regions))
        if hits:
            region_hits[page_index] = hits

        formula_regions = [r for r in regions if r.kind == RegionKind.FORMULA]
        if formula_regions:
            img = renderer.render_page(pdf_path, page_index, settings.formula_dpi)
            crops = [(region, crop_png(img, region.bbox, settings.crop_pad_px)) for region in formula_regions]
            crops = [(region, crop) for region, crop in crops if crop is not None]

            results = recognize_many(recognizer, [crop[0] for _, crop in crops])
            for (region, crop), (raw, _) in zip(crops, results):
                formulas.append(_formula_for_region(region, page_index, crop, raw, rules))

        log.info("page %d: %d formulas", page_index + 1, len(formula_regions))
        if progress:
            progress(n, total_pages)

    return ModelRun(formulas, region_hits)
