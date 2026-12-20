"""Контрактные тесты доменных моделей schema 2.0."""
from __future__ import annotations

import hashlib

import pytest
from pydantic import ValidationError

from book_meta.artifacts import ArtifactStore
from book_meta.models.artifacts import ArtifactRef, ElementAssets
from book_meta.models.bibliography import (
    BibRecord,
    BookIdentifiers,
    FieldCandidate,
    Person,
    ResolutionDecision,
)
from book_meta.models.book_file import SourceInfo
from book_meta.models.cover import Cover, CoverKind
from book_meta.models.document import SCHEMA_VERSION, BookDocument
from book_meta.models.figure import Figure, MediaKind, SemanticKind
from book_meta.models.issues import ExtractionIssue, IssueSeverity
from book_meta.models.location import (
    FlowAnchor,
    Location,
    PageAnchor,
    PageKind,
    Rect,
    VerticalZone,
    vertical_zone_of,
)
from book_meta.models.pagination import PaginationProfile
from book_meta.models.provenance import Provenance, ProvenanceMethod
from book_meta.models.table import Table
from book_meta.models.toc import TocNode

BBOX = Rect(x0=0.2, y0=0.4, x1=0.8, y1=0.5)


def make_location(**kwargs) -> Location:
    data = {
        "block_idx": 1,
        "order": 0,
        "page": PageAnchor(page_index=0, page_number=1, kind=PageKind.PHYSICAL, bbox=BBOX),
    }
    data.update(kwargs)
    return Location(**data)


def make_provenance(**kwargs) -> Provenance:
    data = {
        "extractor": "test.extractor",
        "method": ProvenanceMethod.HEURISTIC,
        "confidence": 0.5,
    }
    data.update(kwargs)
    return Provenance(**data)


def make_source() -> SourceInfo:
    return SourceInfo(
        file="book.pdf",
        sha256="a" * 64,
        format="pdf",
        size=10,
    )


def test_rect_validates_normalized_coordinates():
    assert Rect(x0=0, y0=0, x1=1, y1=1).w == 1
    with pytest.raises(ValidationError):
        Rect(x0=0.6, y0=0.1, x1=0.5, y1=0.2)
    with pytest.raises(ValidationError):
        Rect(x0=-0.1, y0=0.1, x1=0.5, y1=0.2)
    with pytest.raises(ValidationError):
        Rect(x0=0.1, y0=0.1, x1=1.1, y1=0.2)


def test_vertical_zone_boundaries():
    assert vertical_zone_of(Rect(x0=0, y0=0.0, x1=1, y1=0.2)) == VerticalZone.TOP
    assert vertical_zone_of(Rect(x0=0, y0=1 / 3, x1=1, y1=1 / 3)) == VerticalZone.MIDDLE
    assert vertical_zone_of(Rect(x0=0, y0=0.4, x1=1, y1=0.5)) == VerticalZone.MIDDLE
    assert vertical_zone_of(Rect(x0=0, y0=2 / 3, x1=1, y1=2 / 3)) == VerticalZone.BOTTOM
    assert vertical_zone_of(Rect(x0=0, y0=0.8, x1=1, y1=0.9)) == VerticalZone.BOTTOM


def test_page_anchor_derives_number_and_keeps_kind():
    physical = PageAnchor(page_index=0, bbox=BBOX)
    assert physical.page_number == 1
    assert physical.kind == PageKind.PHYSICAL

    synthetic = PageAnchor(
        page_index=3,
        page_number=4,
        printed_label=None,
        kind=PageKind.SYNTHETIC,
        bbox=BBOX,
    )
    assert synthetic.kind == PageKind.SYNTHETIC

    with pytest.raises(ValidationError):
        PageAnchor(page_index=-1, page_number=1)
    with pytest.raises(ValidationError):
        PageAnchor(page_index=0, page_number=0)


def test_location_derives_vertical_zone_and_rejects_mismatch():
    loc = make_location()
    assert loc.vertical_zone == VerticalZone.MIDDLE

    top_bbox = Rect(x0=0.2, y0=0.1, x1=0.8, y1=0.2)
    assert make_location(page=PageAnchor(page_index=0, page_number=1, bbox=top_bbox)).vertical_zone == VerticalZone.TOP

    with pytest.raises(ValidationError):
        make_location(
            page=PageAnchor(page_index=0, page_number=1, bbox=top_bbox),
            vertical_zone=VerticalZone.BOTTOM,
        )
    with pytest.raises(ValidationError):
        make_location(progress=1.5)


def test_flow_anchor_rejects_absolute_or_parent_paths():
    assert FlowAnchor(spine_index=0, href="text/ch01.xhtml").href == "text/ch01.xhtml"
    with pytest.raises(ValidationError):
        FlowAnchor(spine_index=0, href="/etc/passwd")
    with pytest.raises(ValidationError):
        FlowAnchor(spine_index=0, href="../secret.xhtml")
    with pytest.raises(ValidationError):
        FlowAnchor(spine_index=-1, href="text/ch01.xhtml")


def test_provenance_and_extraction_issue_contracts():
    prov = Provenance(
        extractor="bib.opf",
        method="container_meta",
        confidence=None,
        needs_review=True,
        provider="opf",
        source_query="dc:title",
    )
    assert prov.method == ProvenanceMethod.CONTAINER_META
    assert prov.confidence is None

    issue = ExtractionIssue(
        code="metadata_conflicting_candidates",
        stage="extract.metadata",
        severity="warning",
        message="two titles",
        object_id="book",
        location=make_location(),
        provenance=prov,
        details={"fields": ["title"], "count": 2},
    )
    assert issue.severity == IssueSeverity.WARNING
    assert issue.details["count"] == 2

    with pytest.raises(ValidationError):
        Provenance(extractor="x", method="image_model", confidence=1.5)
    with pytest.raises(ValidationError):
        Provenance(extractor="x", method="image_model", confidence=float("nan"))
    with pytest.raises(ValidationError):
        Provenance(extractor="x", method="image_model", extra="nope")


def test_located_elements_table_cover_figure():
    prov = make_provenance()
    preview = ArtifactRef(path="assets/tables/table_1.png", media_type="image/png")
    table = Table(
        id="table_1",
        location=make_location(),
        number="(1.2)",
        provenance=prov,
        assets=ElementAssets(preview_png=preview),
        text="a b",
    )
    assert table.number == "1.2"
    assert table.number_raw == "(1.2)"
    assert table.assets.preview_png == preview
    assert table.cells is None

    cover = Cover(
        id="cover_front",
        location=make_location(),
        provenance=prov,
        cover_kind=CoverKind.FRONT,
    )
    assert cover.cover_kind == CoverKind.FRONT

    figure = Figure(
        id="fig_1",
        location=make_location(),
        provenance=prov,
        semantic_kind=SemanticKind.SCHEME,
        media_kind=MediaKind.VECTOR,
        assets=ElementAssets(svg=ArtifactRef(path="assets/figures/f.svg")),
    )
    assert figure.semantic_kind == SemanticKind.SCHEME
    assert figure.media_kind == MediaKind.VECTOR
    assert figure.assets.svg is not None

    with pytest.raises(ValidationError):
        Table(id="t", location=Location(), provenance=prov)


def test_bibliography_typed_candidates_and_resolutions():
    prov = make_provenance()
    author_candidate = FieldCandidate[list[Person]](
        value=[Person(family="Иванов", given="Иван Иванович", raw="И. И. Иванов")],
        provenance=prov,
        raw_value="И. И. Иванов",
        normalization_notes=["order preserved"],
    )
    year_candidate = FieldCandidate[int](value=2026, provenance=prov, raw_value="2026")
    record = BibRecord(
        cite_key="ivanov_2026_abcdef123456",
        title="Пример книги",
        authors=author_candidate.value,
        publication_kind="учебник",
        year=year_candidate.value,
        publisher="Пример",
        locations=["Москва"],
        identifiers=BookIdentifiers(isbn=["9785000000007"], udc=["51"], bbk=["22.1"]),
        candidates={"authors": [author_candidate], "year": [year_candidate]},
        resolutions={
            "year": ResolutionDecision(
                field_path="year",
                selected_candidate_id="year:0",
                reason_code="only_valid_candidate",
                alternatives_considered=["copyright_year:2019"],
            )
        },
        extensions={"custom": {"nested": True}},
    )
    assert record.publication_kind == "учебник"
    assert record.locations == ["Москва"]
    assert record.identifiers.udc == ["51"]
    assert record.candidates["year"][0].value == 2026
    assert record.resolutions["year"].reason_code == "only_valid_candidate"


def test_book_document_schema_2_fields_and_roundtrip():
    assert SCHEMA_VERSION == "2.0"
    prov = make_provenance()
    issue = ExtractionIssue(
        code="epub_pagination_unavailable",
        stage="read.epub",
        severity="warning",
        message="no renderer",
    )
    doc = BookDocument(
        book_id="0123456789ab",
        source=make_source(),
        bibliography=BibRecord(cite_key="book_0123456789ab"),
        tables=[],
        covers=[],
        toc=[TocNode(title="Глава 1", level=0, block_idx=2)],
        pagination=PaginationProfile(
            profile_id="chromium-800x1200-font1",
            engine="chromium",
            viewport_width=800,
            viewport_height=1200,
            font_scale=1.0,
        ),
        issues=[issue],
        stats={"formulas": 0},
        extensions={"debug": True},
    )
    assert doc.schema_version == "2.0"
    assert doc.source == make_source()
    assert doc.pagination is not None
    assert doc.pagination.engine == "chromium"
    assert doc.issues == [issue]
    assert doc.warnings == ["epub_pagination_unavailable: no renderer"]

    restored = BookDocument.model_validate_json(doc.model_dump_json())
    assert restored == doc


def test_artifact_ref_validation_and_store(tmp_path):
    ref = ArtifactRef(path="assets/formulas/f.png", media_type="image/png")
    assert ref.path == "assets/formulas/f.png"
    with pytest.raises(ValidationError):
        ArtifactRef(path="/abs/f.png")
    with pytest.raises(ValidationError):
        ArtifactRef(path="../f.png")

    store = ArtifactStore(tmp_path / "out")
    data = b"\x89PNGdata"
    stored = store.put(data, "formulas", "../formula_b0001.png")
    assert stored.path == "assets/formulas/formula_b0001.png"
    assert stored.size_bytes == len(data)
    assert stored.sha256 == hashlib.sha256(data).hexdigest()
    assert (tmp_path / "out" / stored.path).read_bytes() == data
