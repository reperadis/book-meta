"""Сквозной проход: CLI -> PDF -> BookIR -> формулы (модель по картинке) -> BookDocument -> book.json."""
import json

import pytest

from book_meta.cli import main
from book_meta.readers import open_book


def test_pdf_to_book_json(pdf_path, tmp_path, fake_paddle, capsys):
    out = tmp_path / "out"
    assert main([str(pdf_path), "-o", str(out)]) == 0

    book = json.loads((out / "book.json").read_text(encoding="utf-8"))
    assert len(book["formulas"]) == 1
    f = book["formulas"][0]
    assert set(f) == {"title", "page", "mathml", "number"}
    assert f["title"] is None
    assert f["page"] == 1
    assert f["mathml"].startswith('<math xmlns="http://www.w3.org/1998/Math/MathML"')
    assert "<msup>" in f["mathml"]            # правила сняли $$ и \tag, LaTeX стал MathML
    assert f["number"] == "1"
    assert book["stats"]["formulas"] == 1

    ir = json.loads((out / "ir.json").read_text(encoding="utf-8"))
    kinds = [b["kind"] for b in ir["blocks"]]
    assert kinds == ["paragraph", "math", "paragraph"]
    assert "Introduction" in ir["blocks"][0]["text"]
    assert "mc" in ir["blocks"][1]["raw"]["text_layer"]
    assert "conserved" in ir["blocks"][2]["text"]

    assert "<math" in capsys.readouterr().out


def test_epub_and_djvu_are_stubs(tmp_path):
    for name in ("a.epub", "a.djvu"):
        p = tmp_path / name
        p.write_bytes(b"")
        with pytest.raises(NotImplementedError):
            open_book(p).read_ir()


def test_cli_reports_stub_without_traceback(tmp_path, capsys):
    p = tmp_path / "a.epub"
    p.write_bytes(b"")
    assert main([str(p), "-o", str(tmp_path / "out")]) == 2
    assert "EPUB" in capsys.readouterr().err


@pytest.mark.xfail(reason="TODO: дешёвые ветки каскада (аннотация / MathML / текстовый слой)", raises=NotImplementedError)
def test_cheap_branches_resolve_formula():
    from book_meta.extractors.formulas.cascade import from_pdf_text_layer
    from book_meta.ir import Block, BlockKind
    from book_meta.models.location import Location

    block = Block(idx=0, kind=BlockKind.MATH, loc=Location(order=0, block_idx=0), raw={"text_layer": "E = mc2"})
    if from_pdf_text_layer(block) is None:
        # TODO: Write a proper TODO there
        raise NotImplementedError


@pytest.mark.xfail(reason="TODO: таблицы, рисунки, оглавление, библиография", strict=True)
def test_other_metadata_extracted(pdf_path, tmp_path, fake_paddle):
    from book_meta.config import Config
    from book_meta.pipeline import build

    doc = build(pdf_path, Config(out_dir=tmp_path))
    assert doc.figures and doc.toc and doc.bibliography.title
