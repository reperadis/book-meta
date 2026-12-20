"""Сквозной проход: CLI -> PDF -> BookIR -> формулы -> BookDocument schema 2.0 -> JSON/assets."""
import json

import pytest

from book_meta.cli import main
from book_meta.readers import open_book
from book_meta.readers.pdf import PdfSource


def test_pdf_to_book_json(pdf_path, tmp_path, fake_paddle, capsys):
    out = tmp_path / "out"
    assert main([str(pdf_path), "-o", str(out)]) == 0

    book = json.loads((out / "book.json").read_text(encoding="utf-8"))
    assert book["schema_version"] == "2.0"
    assert book["source"]["file"] == "book.pdf"
    assert book["source"]["format"] == "pdf"
    assert book["source"]["size"] > 0
    assert len(book["source"]["sha256"]) == 64
    assert book["bibliography"]["cite_key"].startswith("book_")
    assert book["tables"] == []
    assert book["covers"] == []
    assert book["figures"] == []
    assert book["pagination"] is None
    assert book["extensions"] == {}
    assert book["issues"] == []
    assert book["warnings"] == []
    assert book["stats"]["formulas"] == 1
    assert book["stats"]["math_blocks"] == 1
    assert book["stats"]["issues"] == 0

    assert len(book["formulas"]) == 1
    f = book["formulas"][0]
    assert {
        "id", "location", "number", "number_raw", "title", "caption",
        "assets", "provenance", "issues", "mathml", "latex", "mathml_source",
    } <= set(f)
    assert f["id"] == "formula_b0001"
    assert f["title"] is None
    assert f["caption"] is None
    assert f["mathml"].startswith('<math xmlns="http://www.w3.org/1998/Math/MathML"')
    assert "<msup>" in f["mathml"]            # правила сняли $$ и \tag, LaTeX стал MathML
    assert f["latex"] == "E = mc^{2}"
    assert f["mathml_source"] == "image_model"
    assert f["diagnostics"]["raw_latex"] == "$$ E = mc^{2} \\tag{1} $$"
    assert f["diagnostics"]["layout_confidence"] == 0.95
    assert {hit["rule"] for hit in f["diagnostics"]["rule_hits"]} == {"strip_math_delimiters", "strip_tag"}
    assert f["number"] == "1"
    assert f["number_raw"] == "1"
    assert f["issues"] == []

    location = f["location"]
    assert location["block_idx"] == 1
    assert location["order"] == 0
    assert location["vertical_zone"] == "middle"
    assert location["progress"] == 0.0
    assert location["flow"] is None
    page = location["page"]
    assert page["page_index"] == 0
    assert page["page_number"] == 1
    assert page["kind"] == "physical"
    assert page["printed_label"] is None
    assert page["bbox"]["x0"] == pytest.approx(0.35)
    assert page["bbox"]["y0"] == pytest.approx(0.44)
    assert page["bbox"]["x1"] == pytest.approx(0.65)
    assert page["bbox"]["y1"] == pytest.approx(0.50)

    provenance = f["provenance"]
    assert provenance["extractor"] == "formula.paddle"
    assert provenance["method"] == "image_model"
    assert provenance["version"] == "PP-FormulaNet_plus-S"
    assert provenance["confidence"] == 1.0
    assert provenance["needs_review"] is False
    assert provenance["evidence_location"] == "block:1"

    crop = f["assets"]["crop_png"]
    assert crop["path"] == "assets/formulas/formula_b0001.png"
    assert crop["media_type"] == "image/png"
    assert crop["size_bytes"] > 0
    assert f["assets"]["preview_png"] == crop
    crop_file = out / crop["path"]
    assert crop_file.is_file()
    assert crop_file.read_bytes().startswith(b"\x89PNG")

    ir = json.loads((out / "ir.json").read_text(encoding="utf-8"))
    kinds = [b["kind"] for b in ir["blocks"]]
    assert kinds == ["paragraph", "math", "paragraph"]
    assert "Introduction" in ir["blocks"][0]["text"]
    assert "mc" in ir["blocks"][1]["raw"]["text_layer"]
    assert "conserved" in ir["blocks"][2]["text"]

    assert "<math" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("name", "fmt", "can_render", "is_dom"),
    [
        ("a.pdf", "pdf", True, False),
        ("a.epub", "epub", False, True),
        ("a.djvu", "djvu", True, False),
    ],
)
def test_open_book_dispatches_and_exposes_lifecycle(tmp_path, name, fmt, can_render, is_dom):
    """open_book выбирает источник по формату; source имеет capabilities и context manager."""
    path = tmp_path / name
    path.write_bytes(b"x")

    source = open_book(path)
    try:
        assert source.format == fmt
        assert source.capabilities.render is can_render
        assert source.capabilities.dom is is_dom
    finally:
        source.close()

    with open_book(path) as again:
        assert again.format == fmt


def test_pdf_source_close_closes_renderer(tmp_path):
    """PdfSource закрывает переданный renderer; повторный close безопасен."""
    class FakeRenderer:
        def __init__(self):
            self.closed = 0

        def close(self):
            self.closed += 1

    renderer = FakeRenderer()
    source = PdfSource(tmp_path / "a.pdf", layout=object(), renderer=renderer)
    with source:
        assert renderer.closed == 0
    assert renderer.closed == 1
    source.close()
    assert renderer.closed == 2


def test_cli_reports_known_error_without_traceback(tmp_path, capsys):
    """Известная ошибка входа даёт код 2 и сообщение без traceback."""
    p = tmp_path / "a.txt"
    p.write_text("not a book", encoding="utf-8")
    assert main([str(p), "-o", str(tmp_path / "out")]) == 2
    err = capsys.readouterr().err
    assert "error:" in err
    assert "Traceback" not in err


def test_pipeline_creates_one_renderer_and_closes_it(pdf_path, tmp_path, fake_paddle, monkeypatch):
    """Composition root создаёт один renderer на прогон и закрывает его после run."""
    import book_meta.pipeline as pipeline

    real_get_renderer = pipeline.get_renderer
    created = []

    def spy_get_renderer(name="auto"):
        renderer = real_get_renderer(name)
        state = {"closed": False}
        original_close = renderer.close

        def close():
            state["closed"] = True
            original_close()

        renderer.close = close
        created.append(state)
        return renderer

    monkeypatch.setattr(pipeline, "get_renderer", spy_get_renderer)

    assert main([str(pdf_path), "-o", str(tmp_path / "out")]) == 0
    assert len(created) == 1
    assert created[0]["closed"] is True
