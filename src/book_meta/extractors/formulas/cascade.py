"""Каскад формул: дешёвые источники -> проверка -> модель по картинке (formulas.md §2–5).

В текущем P0/P1-срезе активна только модельная ветка PDF; дешёвые helpers оставлены для
будущей реализации, но не вызываются. Каскад использует capabilities источника и его
`render_page`, не создаёт второй renderer и превращает каждый успешный результат в полную
доменную `Formula` с MathML, Location, Provenance, diagnostics, issues и ссылкой на crop.
"""
from __future__ import annotations

import hashlib
import logging
from collections import defaultdict
from dataclasses import dataclass, field

from pydantic import ValidationError

from book_meta.artifacts import ArtifactStore
from book_meta.config import Config
from book_meta.extractors.formulas.image_model import FormulaCandidate, recognize_formulas
from book_meta.extractors.formulas.ir_layout import IRLayout
from book_meta.extractors.formulas.numbering import extract_tag_from_latex
from book_meta.extractors.formulas.recognizers import get_recognizer
from book_meta.ir import Block, BlockKind, BookIR, Region, RegionKind
from book_meta.models.artifacts import ElementAssets
from book_meta.models.diagnostics import RecognitionDiagnostics, RuleHitDiagnostic
from book_meta.models.formula import Formula, MathMLSource
from book_meta.models.issues import ExtractionIssue, IssueSeverity
from book_meta.models.location import Location, PageAnchor, PageKind, Rect
from book_meta.models.provenance import Provenance, ProvenanceMethod
from book_meta.readers.base import BookSource
from book_meta.utils.mathml import latex_to_mathml

log = logging.getLogger(__name__)

# Совместимый алиас: источник MathML для промежуточного кандидата.
FormulaSource = MathMLSource


@dataclass
class RawFormula:
    """LaTeX, полученный из дешёвого источника, ещё до превращения в доменную `Formula`."""

    latex: str
    source: MathMLSource


@dataclass
class FormulaExtraction:
    """Результат formula extractor: успешные формулы и структурированные issues."""

    formulas: list[Formula] = field(default_factory=list)
    issues: list[ExtractionIssue] = field(default_factory=list)

    def __iter__(self):
        """Совместимость: итерация по успешным формулам."""
        return iter(self.formulas)

    def __len__(self) -> int:
        """Совместимость: число успешных формул."""
        return len(self.formulas)

    def __getitem__(self, index):
        """Совместимость: доступ к формуле по индексу."""
        return self.formulas[index]


# --- Проход 1: дешёвые источники, по одному блоку. Кандидат принимается только после проверок. ---

def from_tex_annotation(block: Block) -> RawFormula | None:
    """Ветка 1 каскада: явная TeX-аннотация / `alt` / `data-tex` (EPUB).

    Пока заглушка; реализация native MathML/TeX-аннотаций относится к DOM track (P3).
    """
    return None


def from_mathml(block: Block) -> RawFormula | None:
    """Ветка 2 каскада: встроенный MathML (EPUB) — пока заглушка до P3."""
    return None


def from_pdf_text_layer(block: Block) -> RawFormula | None:
    """Ветка 3 каскада: восстановить LaTeX из текстового слоя PDF (`raw["text_layer"]`)."""
    # TODO: восстановить LaTeX из block.raw["text_layer"], затем latex_check.
    return None


# Порядок веток = порядок дешёвизны: не прошедшая проверку ветка уступает следующей.
CHEAP_SOURCES = (from_tex_annotation, from_mathml, from_pdf_text_layer)


def _bbox_key(page: int, r: Rect) -> tuple[int, float, float, float, float]:
    """Ключ сопоставления кандидата модели с блоком `MATH`: страница + bbox (с округлением)."""
    return page, round(r.x0, 6), round(r.y0, 6), round(r.x1, 6), round(r.y1, 6)


def _formula_id(block: Block) -> str:
    """Стабильный в пределах прогона id формулы по evidence-anchor блока."""
    return f"formula_b{block.idx:04d}"


def _location_from_block(block: Block, fallback_bbox: Rect | None = None) -> Location | None:
    """Собрать Location элемента из Location блока, сохранив block_idx/flow/главу/прогресс."""
    loc = block.loc
    if loc.page is None:
        return None
    page = loc.page
    if page.bbox is None and fallback_bbox is not None:
        page = page.model_copy(update={"bbox": fallback_bbox})
    zone = None if page.bbox is not None else loc.vertical_zone
    try:
        return Location(
            block_idx=loc.block_idx if loc.block_idx is not None else block.idx,
            order=loc.order,
            chapter_path=list(loc.chapter_path),
            page=page,
            flow=loc.flow,
            vertical_zone=zone,
            progress=loc.progress,
        )
    except ValidationError:
        return None


def _candidate_location(c: FormulaCandidate) -> Location:
    """Location кандидата модели, когда подходящий блок IR не найден."""
    return Location(page=PageAnchor(
        page_index=c.page_index,
        page_number=c.page_index + 1,
        kind=PageKind.PHYSICAL,
        bbox=c.bbox,
    ))


def _crop_details(assets: ElementAssets) -> dict:
    """JSON-описание crop ref для issue.details."""
    if assets.crop_png is None:
        return {}
    return {"crop_png": assets.crop_png.model_dump(mode="json")}


def _diagnostics(c: FormulaCandidate) -> RecognitionDiagnostics:
    """Сохранить raw output, layout confidence и все следы LaTeX-правил для review."""
    return RecognitionDiagnostics(
        raw_latex=c.raw_latex,
        layout_confidence=c.layout_confidence,
        rule_hits=[
            RuleHitDiagnostic(
                rule=hit.rule,
                kind=hit.kind.value,
                detail=hit.detail,
                error=hit.error,
            )
            for hit in c.hits
        ],
    )


def _unmatched_candidate_id(c: FormulaCandidate) -> str:
    """Сформировать детерминированный id кандидата, которому не нашёлся блок IR."""
    payload = c.png or f"{c.page_index}:{c.bbox}:{c.raw_latex}".encode("utf-8")
    suffix = hashlib.sha256(payload).hexdigest()[:12]
    return f"formula_unmatched_p{c.page_index + 1:04d}_{suffix}"


def _store_crop(
    artifacts: ArtifactStore | None,
    png: bytes,
    formula_id: str,
    location: Location,
    provenance: Provenance,
    issues_out: list[ExtractionIssue],
) -> ElementAssets:
    """Сохранить PNG-кроп формулы в ArtifactStore и вернуть ссылки на него."""
    if not png or artifacts is None:
        return ElementAssets()
    try:
        ref = artifacts.put(png, "formulas", f"{formula_id}.png")
    except OSError as exc:
        issues_out.append(ExtractionIssue(
            code="asset_extraction_failed",
            stage="extract.formulas",
            severity=IssueSeverity.WARNING,
            message=f"не удалось сохранить crop формулы: {exc}",
            object_id=formula_id,
            location=location,
            provenance=provenance,
            details={"error": repr(exc)},
        ))
        return ElementAssets()
    return ElementAssets(crop_png=ref, preview_png=ref)


def _structured_check_issues(
    c: FormulaCandidate,
    formula_id: str,
    location: Location,
    provenance: Provenance,
) -> list[ExtractionIssue]:
    """Превратить строковые проблемы LaTeX-проверок в structured issues."""
    out: list[ExtractionIssue] = []
    for message in c.issues:
        check, sep, detail = message.partition(": ")
        code = "formula_empty_output" if check == "empty" else "formula_latex_check_failed"
        severity = IssueSeverity.ERROR if check == "empty" else IssueSeverity.WARNING
        details: dict[str, str] = {"check": check}
        if sep:
            details["detail"] = detail
        out.append(ExtractionIssue(
            code=code,
            stage="extract.formulas",
            severity=severity,
            message=message,
            object_id=formula_id,
            location=location,
            provenance=provenance,
            details=details,
        ))
    for hit in c.hits:
        if not hit.error:
            continue
        out.append(ExtractionIssue(
            code="formula_rule_failed",
            stage="extract.formulas",
            severity=IssueSeverity.WARNING,
            message=f"правило {hit.rule} завершилось с ошибкой: {hit.detail}",
            object_id=formula_id,
            location=location,
            provenance=provenance,
            details={"rule": hit.rule, "kind": hit.kind.value, "detail": hit.detail},
        ))
    return out


def _make_provenance(
    recognizer_name: str,
    c: FormulaCandidate,
    config: Config,
    block: Block,
) -> Provenance:
    """Provenance модельной формулы с версией/именем модели из конфигурации."""
    return Provenance(
        extractor=f"formula.{recognizer_name}",
        method=ProvenanceMethod.IMAGE_MODEL,
        version=config.paddle.formula_model,
        confidence=c.confidence,
        needs_review=bool(c.issues) or any(hit.error for hit in c.hits),
        evidence_location=f"block:{block.idx}",
    )


def _to_formula(
    c: FormulaCandidate,
    block: Block,
    *,
    config: Config,
    artifacts: ArtifactStore | None,
    recognizer_name: str,
    issues_out: list[ExtractionIssue],
    force_review: bool = False,
) -> Formula | None:
    """Превратить кандидата модели в полную доменную `Formula` или issue.

    Ошибка MathML/пустой ответ/невалидный номер не роняют книгу: проблема попадает в
    structured issues; при валидном MathML формула принимается (возможно, с issues).
    """
    formula_id = _formula_id(block)
    location = _location_from_block(block, fallback_bbox=c.bbox)
    if location is None:
        issues_out.append(ExtractionIssue(
            code="formula_location_missing",
            stage="extract.formulas",
            severity=IssueSeverity.ERROR,
            message="у блока MATH нет page anchor для принятой формулы",
            object_id=formula_id,
            location=block.loc,
            details={"block_idx": block.idx},
        ))
        return None

    provenance = _make_provenance(recognizer_name, c, config, block)
    if force_review:
        provenance = provenance.model_copy(update={"needs_review": True})
    formula_issues = _structured_check_issues(c, formula_id, location, provenance)
    assets = _store_crop(artifacts, c.png, formula_id, location, provenance, issues_out)

    _, raw_tag = extract_tag_from_latex(c.raw_latex)
    number = c.number if c.number is not None else raw_tag
    number_raw = c.number_raw if c.number_raw is not None else number

    if not c.latex.strip():
        crop_details = _crop_details(assets)
        if any(issue.code == "formula_empty_output" for issue in formula_issues):
            formula_issues = [
                issue.model_copy(update={"details": {**issue.details, **crop_details}})
                if issue.code == "formula_empty_output" else issue
                for issue in formula_issues
            ]
        else:
            formula_issues.append(ExtractionIssue(
                code="formula_empty_output",
                stage="extract.formulas",
                severity=IssueSeverity.ERROR,
                message="пустой LaTeX после правил",
                object_id=formula_id,
                location=location,
                provenance=provenance,
                details={"raw_latex": c.raw_latex, **crop_details},
            ))
        issues_out.extend(formula_issues)
        return None

    try:
        mathml = latex_to_mathml(c.latex)
    except ValueError as exc:
        issues_out.extend(formula_issues)
        issues_out.append(ExtractionIssue(
            code="formula_mathml_invalid",
            stage="extract.formulas",
            severity=IssueSeverity.ERROR,
            message=str(exc),
            object_id=formula_id,
            location=location,
            provenance=provenance,
            details={"latex": c.latex, "raw_latex": c.raw_latex, **_crop_details(assets)},
        ))
        return None

    def build(number_value: str | None, prov: Provenance, issues: list[ExtractionIssue]) -> Formula:
        return Formula(
            id=formula_id,
            location=location,
            number=number_value,
            number_raw=number_raw,
            mathml=mathml,
            latex=c.latex,
            mathml_source=MathMLSource.IMAGE_MODEL,
            diagnostics=_diagnostics(c),
            assets=assets,
            provenance=prov,
            issues=issues,
        )

    try:
        formula = build(number, provenance, list(formula_issues))
    except ValidationError as exc:
        bad_fields = {str(err["loc"][0]) for err in exc.errors() if err.get("loc")}
        if number is not None and "number" in bad_fields:
            provenance = provenance.model_copy(update={"needs_review": True})
            formula_issues.append(ExtractionIssue(
                code="formula_number_invalid",
                stage="extract.formulas",
                severity=IssueSeverity.WARNING,
                message=f"некорректный номер формулы: {number!r}",
                object_id=formula_id,
                location=location,
                provenance=provenance,
                details={"raw_number": number, "error": str(exc)},
            ))
            try:
                formula = build(None, provenance, list(formula_issues))
            except ValidationError as exc2:
                issues_out.extend(formula_issues)
                issues_out.append(ExtractionIssue(
                    code="formula_validation_failed",
                    stage="extract.formulas",
                    severity=IssueSeverity.ERROR,
                    message=str(exc2),
                    object_id=formula_id,
                    location=location,
                    provenance=provenance,
                    details={"latex": c.latex, "raw_latex": c.raw_latex, **_crop_details(assets)},
                ))
                return None
        else:
            issues_out.extend(formula_issues)
            issues_out.append(ExtractionIssue(
                code="formula_validation_failed",
                stage="extract.formulas",
                severity=IssueSeverity.ERROR,
                message=str(exc),
                object_id=formula_id,
                location=location,
                provenance=provenance,
                details={"latex": c.latex, "raw_latex": c.raw_latex, **_crop_details(assets)},
            ))
            return None

    issues_out.extend(formula_issues)
    return formula


def _provenance_method(source: MathMLSource) -> ProvenanceMethod:
    """Сопоставить источник MathML с методом Provenance."""
    return {
        MathMLSource.NATIVE: ProvenanceMethod.MATHML_NATIVE,
        MathMLSource.TEX_ANNOTATION: ProvenanceMethod.TEX_ANNOTATION,
        MathMLSource.PDF_TEXT: ProvenanceMethod.PDF_TEXT,
        MathMLSource.IMAGE_MODEL: ProvenanceMethod.IMAGE_MODEL,
        MathMLSource.MANUAL: ProvenanceMethod.MANUAL,
    }[source]


def _raw_to_formula(
    raw: RawFormula,
    block: Block,
    *,
    issues_out: list[ExtractionIssue],
) -> Formula | None:
    """Превратить результат дешёвой ветки в доменную `Formula` с валидацией MathML."""
    formula_id = _formula_id(block)
    location = _location_from_block(block)
    if location is None:
        issues_out.append(ExtractionIssue(
            code="formula_location_missing",
            stage="extract.formulas",
            severity=IssueSeverity.ERROR,
            message="у блока MATH нет page anchor для принятой формулы",
            object_id=formula_id,
            location=block.loc,
            details={"block_idx": block.idx},
        ))
        return None
    provenance = Provenance(
        extractor="formula.cheap",
        method=_provenance_method(raw.source),
        confidence=1.0,
        needs_review=False,
        evidence_location=f"block:{block.idx}",
    )
    if not raw.latex.strip():
        issues_out.append(ExtractionIssue(
            code="formula_empty_output",
            stage="extract.formulas",
            severity=IssueSeverity.ERROR,
            message="пустой LaTeX дешёвой ветки",
            object_id=formula_id,
            location=location,
            provenance=provenance,
        ))
        return None
    try:
        mathml = latex_to_mathml(raw.latex)
        return Formula(
            id=formula_id,
            location=location,
            mathml=mathml,
            latex=raw.latex,
            mathml_source=raw.source,
            provenance=provenance,
        )
    except (ValueError, ValidationError) as exc:
        issues_out.append(ExtractionIssue(
            code="formula_mathml_invalid",
            stage="extract.formulas",
            severity=IssueSeverity.ERROR,
            message=str(exc),
            object_id=formula_id,
            location=location,
            provenance=provenance,
            details={"latex": raw.latex},
        ))
        return None


def extract(
    ir: BookIR,
    source: BookSource,
    config: Config,
    *,
    artifacts: ArtifactStore | None = None,
) -> FormulaExtraction:
    """Извлечь все формулы книги через image model; дешёвые ветки пока не активны."""
    result = FormulaExtraction()
    math_blocks = [b for b in ir.blocks if b.kind == BlockKind.MATH]
    if not math_blocks:
        return result

    # Осознанное решение P0/P1: только дорогой model path. Дешёвые helpers не вызываются,
    # поэтому смешанная cheap/model очередь и fallback между ветками не участвуют в прогоне.
    queue = list(math_blocks)

    capabilities = getattr(source, "capabilities", None)
    if not bool(getattr(capabilities, "render", False)):
        for block in queue:
            result.issues.append(ExtractionIssue(
                code="formula_recognition_unavailable",
                stage="extract.formulas",
                severity=IssueSeverity.WARNING,
                message="источник не поддерживает рендер страниц для image model",
                object_id=_formula_id(block),
                location=_location_from_block(block),
                details={"reason": "source.capabilities.render=false"},
            ))
        return result

    model_blocks: list[Block] = []

    def reject(block: Block, code: str, message: str, details: dict | None = None) -> None:
        result.issues.append(ExtractionIssue(
            code=code,
            stage="extract.formulas",
            severity=IssueSeverity.ERROR,
            message=message,
            object_id=_formula_id(block),
            location=block.loc,
            details={"block_idx": block.idx, **(details or {})},
        ))

    for block in queue:
        if "region" not in block.raw:
            reject(block, "formula_region_missing", "у блока MATH нет layout-региона для image model")
            continue
        page = block.loc.page
        if page is None or page.bbox is None:
            reject(block, "formula_location_missing", "у блока MATH нет page/bbox для image model")
            continue
        try:
            Region.model_validate(block.raw["region"])
        except ValidationError as exc:
            reject(block, "formula_region_invalid", "некорректный layout-регион блока MATH", {"error": str(exc)})
            continue
        model_blocks.append(block)

    if not model_blocks:
        return result

    s = config.paddle
    recognizer = get_recognizer(config.formula_recognizer, s)
    run = recognize_formulas(
        layout=IRLayout(ir, blocks=model_blocks),
        recognizer=recognizer,
        source=source,
        settings=s,
        include_inline=config.include_inline,
    )
    result.issues.extend(run.issues)

    by_key: dict[tuple[int, float, float, float, float], list[Block]] = defaultdict(list)
    for block in model_blocks:
        page = block.loc.page
        by_key[_bbox_key(page.page_index, page.bbox)].append(block)

    recognizer_name = getattr(recognizer, "name", config.formula_recognizer)
    review_pages = {
        issue.location.page.page_index
        for issue in run.issues
        if issue.code == "formula_rule_failed"
        and issue.location is not None
        and issue.location.page is not None
    }

    matched: list[tuple[Block, FormulaCandidate]] = []
    for c in run.formulas:
        blocks = by_key.get(_bbox_key(c.page_index, c.bbox))
        if not blocks:
            log.warning("кандидат на стр. %d не соответствует ни одному блоку MATH", c.page_index + 1)
            candidate_id = _unmatched_candidate_id(c)
            location = _candidate_location(c)
            provenance = Provenance(
                extractor=f"formula.{recognizer_name}",
                method=ProvenanceMethod.IMAGE_MODEL,
                version=config.paddle.formula_model,
                confidence=c.confidence,
                needs_review=True,
            )
            assets = _store_crop(artifacts, c.png, candidate_id, location, provenance, result.issues)
            result.issues.extend(_structured_check_issues(c, candidate_id, location, provenance))
            result.issues.append(ExtractionIssue(
                code="formula_candidate_unmatched",
                stage="extract.formulas",
                severity=IssueSeverity.WARNING,
                message="кандидат модели не соответствует ни одному блоку MATH",
                object_id=candidate_id,
                location=location,
                provenance=provenance,
                details={
                    "page_index": c.page_index,
                    "bbox": c.bbox.model_dump(mode="json"),
                    "diagnostics": _diagnostics(c).model_dump(mode="json"),
                    **_crop_details(assets),
                },
            ))
            continue
        matched.append((blocks.pop(0), c))
    matched.sort(key=lambda bc: bc[0].idx)

    for remaining_blocks in by_key.values():
        for block in remaining_blocks:
            result.issues.append(ExtractionIssue(
                code="formula_candidate_missing",
                stage="extract.formulas",
                severity=IssueSeverity.WARNING,
                message="для блока MATH не получен сопоставленный кандидат модели",
                object_id=_formula_id(block),
                location=block.loc,
                details={"block_idx": block.idx},
            ))

    for block, candidate in matched:
        formula = _to_formula(
            candidate,
            block,
            config=config,
            artifacts=artifacts,
            recognizer_name=recognizer_name,
            issues_out=result.issues,
            force_review=(
                block.loc.page is not None
                and block.loc.page.page_index in review_pages
            ),
        )
        if formula is not None:
            result.formulas.append(formula)

    for page, hits in run.region_hits.items():
        for hit in hits:
            for removed in hit.removed:
                if removed.kind != RegionKind.FORMULA:
                    continue
                result.issues.append(ExtractionIssue(
                    code="formula_region_filtered",
                    stage="extract.formulas",
                    severity=IssueSeverity.INFO,
                    message=f"правило {hit.rule} отбросило регион формулы",
                    location=Location(page=PageAnchor(
                        page_index=page,
                        page_number=page + 1,
                        kind=PageKind.PHYSICAL,
                        bbox=removed.bbox,
                    )),
                    details={"rule": hit.rule, "detail": hit.detail, "page_index": page},
                ))

    result.formulas.sort(key=lambda f: f.location.block_idx if f.location.block_idx is not None else -1)
    return result
