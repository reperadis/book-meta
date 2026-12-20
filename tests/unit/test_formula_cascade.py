"""Тесты formula cascade: capabilities source, полная Formula, issues и crop refs."""
from __future__ import annotations

import math

import pytest
from PIL import Image

from book_meta.artifacts import ArtifactStore
from book_meta.config import Config
from book_meta.extractors.formulas import cascade
from book_meta.ir import Block, BlockKind, BookIR, Region, RegionKind
from book_meta.models.formula import MathMLSource
from book_meta.models.location import FlowAnchor, Location, PageAnchor, PageKind, Rect, VerticalZone
from book_meta.models.provenance import ProvenanceMethod
from book_meta.readers.base import SourceCapabilities
from book_meta.rules import latex_rule, region_rule
from book_meta.rules.base import REGISTRY

BBOX = Rect(x0=0.3, y0=0.4, x1=0.7, y1=0.46)


class FakeSource:
    format = "pdf"
    capabilities = SourceCapabilities(paged=True, render=True)

    def __init__(self):
        self.render_calls = []

    def render_page(self, page_index, dpi):
        self.render_calls.append((page_index, dpi))
        return Image.new("RGB", (400, 500), "white")


class FakeRecognizer:
    name = "fake"

    def __init__(self, results=None, *, error=None):
        self.results = results
        self.error = error
        self.batch_sizes = []

    def recognize_batch(self, pngs):
        self.batch_sizes.append(len(pngs))
        if self.error is not None:
            raise self.error
        if callable(self.results):
            return self.results(len(pngs))
        if self.results is not None:
            return list(self.results)[:len(pngs)] if len(self.results) >= len(pngs) else list(self.results)
        return [("$$ E = mc^{2} \\tag{1} $$", math.nan) for _ in pngs]


def make_block(
    idx: int = 0,
    *,
    bbox: Rect = BBOX,
    page_index: int = 0,
    kind: PageKind = PageKind.PHYSICAL,
    flow: FlowAnchor | None = None,
) -> Block:
    region = Region(
        kind=RegionKind.FORMULA,
        raw_label="formula",
        bbox=bbox,
        page_index=page_index,
        confidence=0.9,
    )
    loc = Location(
        order=0,
        block_idx=idx,
        page=PageAnchor(
            page_index=page_index,
            page_number=page_index + 1,
            kind=kind,
            bbox=bbox,
        ),
        flow=flow,
        progress=0.0,
    )
    return Block(
        idx=idx,
        kind=BlockKind.MATH,
        loc=loc,
        raw={"region": region.model_dump(mode="json"), "text_layer": "E = mc2"},
    )


def make_ir(blocks: list[Block]) -> BookIR:
    return BookIR(
        source_path="book.pdf",
        format="pdf",
        container_meta={},
        toc=[],
        blocks=blocks,
        n_pages=1,
        page_labels={},
    )


def run_cascade(ir, source, recognizer, tmp_path, monkeypatch):
    monkeypatch.setattr(cascade, "get_recognizer", lambda name, settings: recognizer)
    return cascade.extract(
        ir,
        source,
        Config(),
        artifacts=ArtifactStore(tmp_path / "out"),
    )


def test_successful_formula_preserves_location_provenance_issues_and_crop(tmp_path, monkeypatch):
    source = FakeSource()
    recognizer = FakeRecognizer()
    result = run_cascade(make_ir([make_block()]), source, recognizer, tmp_path, monkeypatch)

    assert len(result.formulas) == 1
    assert result.issues == []
    formula = result.formulas[0]
    assert formula.id == "formula_b0000"
    assert formula.mathml_source == MathMLSource.IMAGE_MODEL
    assert formula.latex == "E = mc^{2}"
    assert formula.number == "1"
    assert formula.number_raw == "1"
    assert formula.mathml.startswith('<math xmlns="http://www.w3.org/1998/Math/MathML"')
    assert formula.location.block_idx == 0
    assert formula.location.page is not None
    assert formula.location.page.page_index == 0
    assert formula.location.page.page_number == 1
    assert formula.location.page.kind == PageKind.PHYSICAL
    assert formula.location.page.bbox == BBOX
    assert formula.location.vertical_zone == VerticalZone.MIDDLE
    assert formula.provenance.extractor == "formula.fake"
    assert formula.provenance.method == ProvenanceMethod.IMAGE_MODEL
    assert formula.provenance.confidence == 1.0
    assert formula.provenance.needs_review is False
    assert formula.provenance.evidence_location == "block:0"
    assert formula.issues == []
    assert formula.diagnostics is not None
    assert formula.diagnostics.raw_latex == "$$ E = mc^{2} \\tag{1} $$"
    assert formula.diagnostics.layout_confidence == 0.9
    assert {hit.rule for hit in formula.diagnostics.rule_hits} == {"strip_math_delimiters", "strip_tag"}
    assert all(not hit.error for hit in formula.diagnostics.rule_hits)

    crop = formula.assets.crop_png
    assert crop is not None
    assert crop.path == "assets/formulas/formula_b0000.png"
    assert formula.assets.preview_png == crop
    assert (tmp_path / "out" / crop.path).read_bytes().startswith(b"\x89PNG")
    assert source.render_calls == [(0, Config().paddle.formula_dpi)]
    assert recognizer.batch_sizes == [1]


def test_flow_anchor_and_synthetic_page_are_preserved(tmp_path, monkeypatch):
    flow = FlowAnchor(spine_index=2, href="text/ch02.xhtml", epub_cfi="epubcfi(/6/4!/4/2)")
    block = make_block(kind=PageKind.SYNTHETIC, flow=flow)
    source = FakeSource()
    result = run_cascade(make_ir([block]), source, FakeRecognizer(), tmp_path, monkeypatch)

    formula = result.formulas[0]
    assert formula.location.page is not None
    assert formula.location.page.kind == PageKind.SYNTHETIC
    assert formula.location.flow == flow
    assert formula.location.vertical_zone == VerticalZone.MIDDLE


def test_invalid_number_is_issue_but_formula_survives(tmp_path, monkeypatch):
    recognizer = FakeRecognizer([("$$ x \\tag{2..3} $$", math.nan)])
    result = run_cascade(make_ir([make_block()]), FakeSource(), recognizer, tmp_path, monkeypatch)

    assert len(result.formulas) == 1
    formula = result.formulas[0]
    assert formula.number is None
    assert formula.number_raw == "2..3"
    assert formula.provenance.needs_review is True
    assert [i.code for i in formula.issues] == ["formula_number_invalid"]
    assert any(i.code == "formula_number_invalid" for i in result.issues)
    assert formula.mathml.startswith("<math")


def test_empty_model_output_is_issue_with_crop_not_formula(tmp_path, monkeypatch):
    recognizer = FakeRecognizer([("", math.nan)])
    result = run_cascade(make_ir([make_block()]), FakeSource(), recognizer, tmp_path, monkeypatch)

    assert result.formulas == []
    assert len(result.issues) == 1
    issue = result.issues[0]
    assert issue.code == "formula_empty_output"
    assert issue.severity.value == "error"
    assert issue.location is not None
    assert issue.location.block_idx == 0
    crop_path = issue.details["crop_png"]["path"]
    assert crop_path == "assets/formulas/formula_b0000.png"
    assert (tmp_path / "out" / crop_path).is_file()


def test_mathml_conversion_failure_is_issue_not_exception(tmp_path, monkeypatch):
    monkeypatch.setattr(cascade, "latex_to_mathml", lambda latex: (_ for _ in ()).throw(ValueError("bad mathml")))
    result = run_cascade(make_ir([make_block()]), FakeSource(), FakeRecognizer(), tmp_path, monkeypatch)

    assert result.formulas == []
    codes = [i.code for i in result.issues]
    assert "formula_mathml_invalid" in codes
    issue = next(i for i in result.issues if i.code == "formula_mathml_invalid")
    assert issue.details["latex"] == "E = mc^{2}"
    assert issue.details["crop_png"]["path"].endswith("formula_b0000.png")


def test_source_without_render_capability_does_not_call_model(tmp_path, monkeypatch):
    class NoRenderSource:
        capabilities = SourceCapabilities(dom=True, assets=True, native_mathml=True)

    def fail_get_recognizer(name, settings):
        raise AssertionError("recognizer must not be created without render capability")

    monkeypatch.setattr(cascade, "get_recognizer", fail_get_recognizer)
    result = cascade.extract(
        make_ir([make_block()]),
        NoRenderSource(),
        Config(),
        artifacts=ArtifactStore(tmp_path / "out"),
    )
    assert result.formulas == []
    assert [i.code for i in result.issues] == ["formula_recognition_unavailable"]


def test_recognizer_exception_is_structured_issue(tmp_path, monkeypatch):
    recognizer = FakeRecognizer(error=RuntimeError("model boom"))
    result = run_cascade(make_ir([make_block()]), FakeSource(), recognizer, tmp_path, monkeypatch)

    assert result.formulas == []
    assert any(i.code == "recognizer_failed" for i in result.issues)


def test_result_count_mismatch_is_not_silently_zipped(tmp_path, monkeypatch):
    second_bbox = Rect(x0=0.3, y0=0.6, x1=0.7, y1=0.66)
    blocks = [
        make_block(0, bbox=BBOX),
        make_block(1, bbox=second_bbox),
    ]
    recognizer = FakeRecognizer([("$$ x $$", math.nan)])
    result = run_cascade(make_ir(blocks), FakeSource(), recognizer, tmp_path, monkeypatch)

    assert len(result.formulas) == 1
    assert result.formulas[0].location.block_idx == 0
    codes = [i.code for i in result.issues]
    assert "recognizer_result_count_mismatch" in codes
    assert "formula_empty_output" in codes
    mismatch = next(i for i in result.issues if i.code == "recognizer_result_count_mismatch")
    assert mismatch.details["expected"] == 2
    assert mismatch.details["actual"] == 1


def test_formula_with_latex_check_issues_is_accepted_with_review(tmp_path, monkeypatch):
    recognizer = FakeRecognizer([("$$ \\frac{a}{b $$", math.nan)])
    result = run_cascade(make_ir([make_block()]), FakeSource(), recognizer, tmp_path, monkeypatch)

    assert len(result.formulas) == 1
    formula = result.formulas[0]
    assert formula.provenance.needs_review is True
    assert any(i.code == "formula_latex_check_failed" for i in formula.issues)
    assert any(i.code == "formula_latex_check_failed" for i in result.issues)


def test_only_model_branch_is_active(tmp_path, monkeypatch):
    def cheap_branch_must_not_run(block):
        raise AssertionError("дешёвая ветка не должна вызываться в P0/P1 model-only режиме")

    monkeypatch.setattr(cascade, "CHEAP_SOURCES", (cheap_branch_must_not_run,))
    recognizer = FakeRecognizer()
    result = run_cascade(make_ir([make_block()]), FakeSource(), recognizer, tmp_path, monkeypatch)

    assert len(result.formulas) == 1
    assert result.formulas[0].mathml_source == MathMLSource.IMAGE_MODEL
    assert recognizer.batch_sizes == [1]


def test_math_block_without_region_gets_structured_issue(tmp_path, monkeypatch):
    block = make_block()
    block.raw = {}
    recognizer = FakeRecognizer()
    result = run_cascade(make_ir([block]), FakeSource(), recognizer, tmp_path, monkeypatch)

    assert result.formulas == []
    assert [i.code for i in result.issues] == ["formula_region_missing"]
    assert result.issues[0].object_id == "formula_b0000"
    assert recognizer.batch_sizes == []


def test_math_block_without_bbox_gets_structured_issue(tmp_path, monkeypatch):
    block = make_block()
    block.loc.page = block.loc.page.model_copy(update={"bbox": None})
    result = run_cascade(make_ir([block]), FakeSource(), FakeRecognizer(), tmp_path, monkeypatch)

    assert result.formulas == []
    assert [i.code for i in result.issues] == ["formula_location_missing"]


def test_unmatched_candidate_keeps_crop_diagnostics_and_missing_block_issue(tmp_path, monkeypatch):
    block = make_block()
    other_bbox = Rect(x0=0.5, y0=0.6, x1=0.8, y1=0.66)
    block.raw["region"] = Region(
        kind=RegionKind.FORMULA,
        raw_label="formula",
        bbox=other_bbox,
        page_index=0,
        confidence=0.9,
    ).model_dump(mode="json")
    result = run_cascade(make_ir([block]), FakeSource(), FakeRecognizer(), tmp_path, monkeypatch)

    assert result.formulas == []
    unmatched = next(i for i in result.issues if i.code == "formula_candidate_unmatched")
    assert unmatched.object_id.startswith("formula_unmatched_p0001_")
    assert unmatched.details["diagnostics"]["raw_latex"] == "$$ E = mc^{2} \\tag{1} $$"
    assert unmatched.details["diagnostics"]["layout_confidence"] == 0.9
    crop_path = unmatched.details["crop_png"]["path"]
    assert (tmp_path / "out" / crop_path).read_bytes().startswith(b"\x89PNG")
    missing = next(i for i in result.issues if i.code == "formula_candidate_missing")
    assert missing.object_id == "formula_b0000"
    assert missing.location.block_idx == 0


def test_latex_rule_failure_is_structured_and_marks_formula_for_review(tmp_path, monkeypatch):
    @latex_rule("test_formula_latex_boom")
    def broken_rule(latex, ctx):
        raise RuntimeError("latex rule boom")

    try:
        result = run_cascade(make_ir([make_block()]), FakeSource(), FakeRecognizer(), tmp_path, monkeypatch)
    finally:
        REGISTRY._entries.pop("test_formula_latex_boom", None)

    assert len(result.formulas) == 1
    formula = result.formulas[0]
    assert formula.provenance.needs_review is True
    assert formula.provenance.confidence < 1.0
    issue = next(i for i in formula.issues if i.code == "formula_rule_failed")
    assert issue.details["rule"] == "test_formula_latex_boom"
    assert any(i.code == "formula_rule_failed" for i in result.issues)
    assert formula.diagnostics is not None
    failed_hit = next(hit for hit in formula.diagnostics.rule_hits if hit.rule == "test_formula_latex_boom")
    assert failed_hit.error is True
    assert formula.diagnostics.raw_latex.startswith("$$")


def test_region_rule_failure_is_structured_and_marks_page_formula_for_review(tmp_path, monkeypatch):
    @region_rule("test_formula_region_boom", order=1)
    def broken_region_rule(regions, ctx):
        raise RuntimeError("region rule boom")

    try:
        result = run_cascade(make_ir([make_block()]), FakeSource(), FakeRecognizer(), tmp_path, monkeypatch)
    finally:
        REGISTRY._entries.pop("test_formula_region_boom", None)

    assert len(result.formulas) == 1
    formula = result.formulas[0]
    assert formula.provenance.needs_review is True
    issue = next(i for i in result.issues if i.code == "formula_rule_failed")
    assert issue.details["rule"] == "test_formula_region_boom"
    assert issue.details["kind"] == "regions"
    assert issue.location.page.page_index == 0
