"""Тесты полной доменной модели `Formula`, MathML-контракта и compact projection."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from book_meta.models.artifacts import ArtifactRef, ElementAssets
from book_meta.models.formula import Formula, MathMLSource
from book_meta.models.issues import ExtractionIssue, IssueSeverity
from book_meta.models.location import (
    FlowAnchor,
    Location,
    PageAnchor,
    PageKind,
    Rect,
    VerticalZone,
)
from book_meta.models.mathml import validate_mathml
from book_meta.models.projections import SimpleFormulaProjection
from book_meta.models.provenance import Provenance, ProvenanceMethod
from book_meta.utils.mathml import latex_to_mathml

MATHML = '<math xmlns="http://www.w3.org/1998/Math/MathML"><mi>x</mi></math>'
BBOX = Rect(x0=0.3, y0=0.4, x1=0.7, y1=0.46)


def location(
    *,
    page: PageAnchor | None = None,
    flow: FlowAnchor | None = None,
) -> Location:
    if page is None:
        page = PageAnchor(
            page_index=0,
            page_number=1,
            kind=PageKind.PHYSICAL,
            bbox=BBOX,
        )
    return Location(block_idx=2, order=0, page=page, flow=flow)


def provenance(**kwargs) -> Provenance:
    return Provenance(
        extractor="formula.paddle",
        method=ProvenanceMethod.IMAGE_MODEL,
        confidence=1.0,
        **kwargs,
    )


def formula(**kwargs) -> Formula:
    data = {
        "id": "formula_b0002",
        "location": location(),
        "mathml": MATHML,
        "mathml_source": MathMLSource.IMAGE_MODEL,
        "provenance": provenance(),
    }
    data.update(kwargs)
    return Formula(**data)


def test_formula_contains_full_domain_fields():
    """Полная формула содержит id, Location, provenance, assets, issues и источник MathML."""
    crop = ArtifactRef(path="assets/formulas/formula_b0002.png", media_type="image/png")
    issue = ExtractionIssue(
        code="formula_latex_check_failed",
        stage="extract.formulas",
        severity=IssueSeverity.WARNING,
        message="unbalanced_braces: 1 != 0",
    )
    f = formula(
        title="Теорема Пифагора",
        number="(2.3)",
        mathml=latex_to_mathml("E = mc^{2}"),
        latex="E = mc^{2}",
        assets=ElementAssets(crop_png=crop, preview_png=crop),
        issues=[issue],
    )

    assert f.id == "formula_b0002"
    assert f.title == "Теорема Пифагора"
    assert f.number == "2.3"
    assert f.number_raw == "(2.3)"
    assert f.location.block_idx == 2
    assert f.location.page is not None
    assert f.location.page.page_number == 1
    assert f.location.vertical_zone == VerticalZone.MIDDLE
    assert f.provenance.method == ProvenanceMethod.IMAGE_MODEL
    assert f.assets.crop_png == crop
    assert f.issues == [issue]
    assert f.mathml_source == MathMLSource.IMAGE_MODEL
    assert "<msup>" in f.mathml


def test_formula_allows_missing_optional_fields():
    """Название, номер, LaTeX и assets не обязательны для каждой формулы."""
    f = formula()

    assert f.title is None
    assert f.number is None
    assert f.latex is None
    assert f.assets.crop_png is None
    assert f.issues == []


def test_formula_requires_page_anchor_and_vertical_zone():
    """Принятая формула обязана иметь page anchor и vertical_zone."""
    with pytest.raises(ValidationError):
        formula(location=Location(block_idx=0))
    with pytest.raises(ValidationError):
        formula(location=Location(
            block_idx=0,
            page=PageAnchor(page_index=0, page_number=1, kind=PageKind.PHYSICAL),
        ))
    with pytest.raises(ValidationError):
        Formula(id="f", mathml=MATHML, mathml_source=MathMLSource.IMAGE_MODEL, provenance=provenance())


def test_formula_accepts_epub_synthetic_page_and_flow_anchor():
    """EPUB-формула не обязана иметь физический PDF page: synthetic page + flow anchor допустимы."""
    page = PageAnchor(
        page_index=3,
        page_number=4,
        kind=PageKind.SYNTHETIC,
        bbox=Rect(x0=0.2, y0=0.1, x1=0.8, y1=0.2),
    )
    flow = FlowAnchor(spine_index=1, href="text/ch01.xhtml", epub_cfi="epubcfi(/6/4!/4/2)")
    f = formula(location=Location(block_idx=5, page=page, flow=flow))

    assert f.location.page is not None
    assert f.location.page.kind == PageKind.SYNTHETIC
    assert f.location.flow == flow
    assert f.location.vertical_zone == VerticalZone.TOP


@pytest.mark.parametrize(
    "mathml",
    [
        "",
        "not xml",
        "<math><mi>x</mi></math>",
        '<math xmlns="http://www.w3.org/1998/Math/MathML"></math>',
        '<math xmlns="http://www.w3.org/1998/Math/MathML"><mrow/></math>',
        '<!DOCTYPE math [<!ENTITY x "y">]><math xmlns="http://www.w3.org/1998/Math/MathML"><mi>&x;</mi></math>',
    ],
)
def test_formula_rejects_invalid_mathml(mathml):
    """MathML должен быть безопасным XML с корнем MathML и непустым выражением."""
    with pytest.raises((ValidationError, ValueError)):
        formula(mathml=mathml)


@pytest.mark.parametrize("number", ["", "()", "2..3", "2 3"])
def test_formula_rejects_invalid_number(number):
    """Номер не может быть пустым или содержать посторонние символы."""
    with pytest.raises(ValidationError):
        formula(number=number)


def test_formula_rejects_unknown_fields():
    """Служебные/лишние поля не попадают в итоговую модель."""
    with pytest.raises(ValidationError):
        formula(page=1)


def test_formula_serializes_and_roundtrips_json():
    """JSON round-trip сохраняет MathML, Location, Provenance, issues и assets."""
    crop = ArtifactRef(path="assets/formulas/f.png", media_type="image/png")
    issue = ExtractionIssue(
        code="formula_latex_check_failed",
        stage="extract.formulas",
        severity=IssueSeverity.WARNING,
        message="warning",
    )
    f = formula(
        number="1.1",
        latex="x",
        assets=ElementAssets(crop_png=crop),
        issues=[issue],
    )

    dumped = f.model_dump_json()
    restored = Formula.model_validate_json(dumped)

    assert restored == f
    assert restored.mathml == MATHML
    assert restored.location.vertical_zone == VerticalZone.MIDDLE
    assert restored.assets.crop_png is not None
    assert restored.assets.crop_png.path == "assets/formulas/f.png"


def test_simple_formula_projection_is_explicit_compact_export():
    """Четырёхполевой JSON остаётся отдельной projection и не урезает доменную Formula."""
    f = formula(title="Формула", number="2.3")

    projected = SimpleFormulaProjection.from_formula(f)

    assert projected.model_dump() == {
        "title": "Формула",
        "page": 1,
        "mathml": MATHML,
        "number": "2.3",
    }
    assert f.location.block_idx == 2
    assert f.provenance.method == ProvenanceMethod.IMAGE_MODEL


def test_latex_to_mathml_returns_valid_mathml():
    """Конвертер из модельного LaTeX даёт MathML, проходящий валидацию."""
    mathml = latex_to_mathml("E = mc^{2}")

    assert validate_mathml(mathml) == mathml
    assert mathml.startswith('<math xmlns="http://www.w3.org/1998/Math/MathML"')
    assert "<msup>" in mathml


def test_latex_to_mathml_rejects_empty_and_entities():
    with pytest.raises(ValueError):
        latex_to_mathml("   ")
    with pytest.raises(ValueError):
        validate_mathml(
            '<!DOCTYPE math [<!ENTITY x "y">]>'
            '<math xmlns="http://www.w3.org/1998/Math/MathML"><mi>&x;</mi></math>'
        )
