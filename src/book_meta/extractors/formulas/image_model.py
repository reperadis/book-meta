"""Шаг 4 каскада формул: регионы IR -> кропы через source -> модель -> LaTeX -> эвристики.

Здесь только «модельная» часть. Дешёвые ветки и сборка доменной `Formula` находятся в cascade.py.
"""
from __future__ import annotations

import io
import logging
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

from book_meta.extractors.formulas.recognizers import (
    FormulaRecognizer,
    RecognizerResultCountError,
    recognize_many,
)
from book_meta.ir import Region, RegionKind
from book_meta.models.issues import ExtractionIssue, IssueSeverity
from book_meta.models.location import Location, PageAnchor, PageKind, Rect
from book_meta.readers.base import PageSource
from book_meta.readers.layout_base import LayoutAdapter
from book_meta.rules import LatexContext, PageContext, RuleHit, RuleSet, default_rules
from book_meta.rules.latex import confidence_from_issues
from book_meta.utils.paddle_runtime import PaddleSettings
from book_meta.utils.render import PageRenderer

log = logging.getLogger(__name__)


class _PathPageSource:
    """Совместимый адаптер для прямого вызова image_model с путём и renderer (вне cascade)."""

    def __init__(self, path: str | Path, renderer: PageRenderer):
        self.path = path
        self.renderer = renderer

    def render_page(self, page_index: int, dpi: int) -> Image.Image:
        return self.renderer.render_page(self.path, page_index, dpi)

    def render(self, page_index: int, bbox: Rect, dpi: int) -> Image.Image:
        img = self.render_page(page_index, dpi)
        w, h = img.size
        return img.crop((int(bbox.x0 * w), int(bbox.y0 * h), int(bbox.x1 * w), int(bbox.y1 * h)))


@dataclass
class FormulaCandidate:
    """Результат распознавания одного региона: LaTeX после правил, проверки, кроп и уверенность.

    Ещё не доменная `Formula`: здесь нет `Location`/`Provenance` — их добавляет каскад.
    """

    page_index: int
    bbox: Rect                       # нормированный bbox региона (без полей кропа)
    latex: str                       # после правил
    raw_latex: str                   # как выдала модель
    confidence: float                # оценка по проверкам (модель своей не даёт)
    layout_confidence: float
    issues: list[str]                # что не понравилось проверкам; непусто => на ревью
    hits: list[RuleHit]              # сработавшие правила над LaTeX
    png: bytes = field(repr=False, default=b"")
    number: str | None = None
    number_raw: str | None = None


@dataclass
class ModelRun:
    """Результат прохода по книге: кандидаты, сработавшие правила и структурированные issues."""

    formulas: list[FormulaCandidate]
    region_hits: dict[int, list[RuleHit]]  # страница -> сработавшие правила над регионами
    issues: list[ExtractionIssue] = field(default_factory=list)


def _region_location(region: Region) -> Location:
    """Location региона страницы для issue (без block_idx: его добавит каскад при сопоставлении)."""
    page = PageAnchor(
        page_index=region.page_index,
        page_number=region.page_index + 1,
        kind=PageKind.PHYSICAL,
        bbox=region.bbox,
    )
    return Location(page=page)


def _page_location(page_index: int) -> Location:
    """Location страницы без bbox — для ошибок рендера/распознавания всей страницы."""
    return Location(page=PageAnchor(
        page_index=page_index,
        page_number=page_index + 1,
        kind=PageKind.PHYSICAL,
    ))


def _rule_failure_issue(hit: RuleHit, location: Location, page_index: int) -> ExtractionIssue:
    """Превратить ошибку правила в structured issue вместо одного лога."""
    return ExtractionIssue(
        code="formula_rule_failed",
        stage="extract.formulas",
        severity=IssueSeverity.WARNING,
        message=f"правило {hit.rule} завершилось с ошибкой: {hit.detail}",
        location=location,
        details={
            "rule": hit.rule,
            "kind": hit.kind.value,
            "detail": hit.detail,
            "page_index": page_index,
        },
    )


def crop_png(img: Image.Image, rect: Rect, pad_px: int) -> tuple[bytes, tuple[int, int]] | None:
    """Вырезать `rect` с полями `pad_px` и вернуть PNG-байты и размер; None — если кроп вырожденный."""
    w, h = img.size
    box = (
        max(0, int(rect.x0 * w) - pad_px), max(0, int(rect.y0 * h) - pad_px),
        min(w, int(rect.x1 * w) + pad_px), min(h, int(rect.y1 * h) + pad_px),
    )
    if box[2] - box[0] < 2 or box[3] - box[1] < 2:
        return None
    crop = img.crop(box)
    buf = io.BytesIO()
    crop.save(buf, format="PNG")
    return buf.getvalue(), crop.size


def recognize_formulas(
    pdf_path: str | Path | None = None,
    *,
    layout: LayoutAdapter,
    recognizer: FormulaRecognizer,
    source: PageSource | None = None,
    renderer: PageRenderer | None = None,
    settings: PaddleSettings | None = None,
    rules: RuleSet | None = None,
    include_inline: bool = False,
    pages: Iterable[int] | None = None,
    progress: Callable[[int, int], None] | None = None,
) -> ModelRun:
    """Модельная ветка каскада: регионы -> кропы через source -> batch распознавателя -> LaTeX.

    В каскаде рендер страницы берётся из source capability, а не из пути к файлу и не из нового
    renderer. `pdf_path`+`renderer` оставлены только как совместимый адаптер прямого вызова.
    Layout-регионы фильтруются правилами, LaTeX проходит `apply_latex` и `check_latex`.
    Ошибка рендера/распознавания одной страницы превращается в issue и не роняет книгу.
    """
    s = settings or PaddleSettings()
    if rules is None:
        rules = default_rules(disabled=["drop_inline_formulas"] if include_inline else [])

    if source is None:
        if pdf_path is None or renderer is None:
            raise ValueError("recognize_formulas требует source или пару pdf_path + renderer")
        source = _PathPageSource(pdf_path, renderer)
        layout_path = pdf_path
    else:
        layout_path = None

    by_page: dict[int, list[Region]] = defaultdict(list)
    for r in layout.regions(layout_path, pages):
        by_page[r.page_index].append(r)

    formulas: list[FormulaCandidate] = []
    region_hits: dict[int, list[RuleHit]] = {}
    issues: list[ExtractionIssue] = []
    for n, (page, raw_regions) in enumerate(sorted(by_page.items()), 1):
        regions, hits = rules.apply_regions(raw_regions, PageContext(page, raw_regions))
        if hits:
            region_hits[page] = hits
        for hit in hits:
            if hit.error:
                issues.append(_rule_failure_issue(hit, _page_location(page), page))
        found = [r for r in regions if r.kind == RegionKind.FORMULA]
        if found:
            try:
                img = source.render_page(page, s.formula_dpi)
            except Exception as exc:  # noqa: BLE001 - ошибка страницы не должна ронять книгу
                log.exception("render page %d failed", page + 1)
                issues.append(ExtractionIssue(
                    code="formula_render_failed",
                    stage="extract.formulas",
                    severity=IssueSeverity.ERROR,
                    message=f"не удалось отрендерить страницу {page + 1}: {exc}",
                    location=_page_location(page),
                    details={"page_index": page, "error": repr(exc)},
                ))
                found = []
            crops: list[tuple[Region, tuple[bytes, tuple[int, int]]]] = []
            for r in found:
                crop = crop_png(img, r.bbox, s.crop_pad_px)
                if crop is None:
                    issues.append(ExtractionIssue(
                        code="formula_crop_failed",
                        stage="extract.formulas",
                        severity=IssueSeverity.WARNING,
                        message="вырожденный кроп региона формулы",
                        location=_region_location(r),
                        details={"page_index": page, "bbox": r.bbox.model_dump(mode="json")},
                    ))
                else:
                    crops.append((r, crop))
            if crops:
                count_error: RecognizerResultCountError | None = None
                try:
                    results = list(recognize_many(recognizer, [c[1][0] for c in crops]))
                except RecognizerResultCountError as exc:
                    log.error("recognizer result count mismatch on page %d: %s", page + 1, exc)
                    results = []
                    count_error = exc
                except Exception as exc:  # noqa: BLE001 - модель может упасть на одной странице
                    log.exception("recognizer failed on page %d", page + 1)
                    issues.append(ExtractionIssue(
                        code="recognizer_failed",
                        stage="extract.formulas",
                        severity=IssueSeverity.ERROR,
                        message=f"распознаватель формул упал на странице {page + 1}: {exc}",
                        location=_page_location(page),
                        details={"page_index": page, "error": repr(exc)},
                    ))
                    results = []
                if count_error is not None:
                    issues.append(ExtractionIssue(
                        code="recognizer_result_count_mismatch",
                        stage="extract.formulas",
                        severity=IssueSeverity.ERROR,
                        message=f"страница {page + 1}: {count_error}",
                        location=_page_location(page),
                        details={
                            "page_index": page,
                            "expected": len(crops),
                            "actual": count_error.actual,
                            "chunk_expected": count_error.expected,
                            "chunk_actual": count_error.actual,
                        },
                    ))
                elif len(results) != len(crops):
                    issues.append(ExtractionIssue(
                        code="recognizer_result_count_mismatch",
                        stage="extract.formulas",
                        severity=IssueSeverity.ERROR if len(results) < len(crops) else IssueSeverity.WARNING,
                        message=(
                            f"страница {page + 1}: распознаватель вернул {len(results)} "
                            f"результатов на {len(crops)} кропов"
                        ),
                        location=_page_location(page),
                        details={
                            "page_index": page,
                            "expected": len(crops),
                            "actual": len(results),
                        },
                    ))
                for i, (r, (png, (w, h))) in enumerate(crops):
                    missing_result = i >= len(results)
                    raw = "" if missing_result else str(results[i][0])
                    ctx = LatexContext(width_px=w, height_px=h, region=r)
                    latex, latex_hits = rules.apply_latex(raw, ctx)
                    check_issues = rules.check_latex(latex, ctx)
                    if missing_result:
                        check_issues.append("recognizer_result_count_mismatch: результат модели отсутствует")
                    confidence_issues = check_issues + [
                        f"{hit.rule}: {hit.detail}" for hit in latex_hits if hit.error
                    ]
                    formulas.append(FormulaCandidate(
                        page_index=page,
                        bbox=r.bbox,
                        latex=latex,
                        raw_latex=raw,
                        confidence=confidence_from_issues(confidence_issues),
                        layout_confidence=r.confidence,
                        issues=check_issues,
                        hits=latex_hits,
                        png=png,
                        number=ctx.formula_number,
                        number_raw=ctx.formula_number_raw,
                    ))
        log.info("page %d: %d formulas", page + 1, len(found))
        if progress:
            progress(n, len(by_page))
    return ModelRun(formulas, region_hits, issues)
