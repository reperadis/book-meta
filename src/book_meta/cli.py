"""book-meta book.pdf -o out/ [--pages 5-9] [--threads 4] ...  ->  out/book.json + out/ir.json"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from book_meta.config import Config
from book_meta.exporters import write_book_json, write_ir_json
from book_meta.pipeline import run
from book_meta.utils.paddle_runtime import ModelDependencyError, PaddleSettings


def _parser() -> argparse.ArgumentParser:
    """Собрать парсер аргументов командной строки."""
    ap = argparse.ArgumentParser(prog="book-meta", description=__doc__)
    ap.add_argument("path", type=Path, help="PDF (EPUB и DjVu пока заглушки)")
    ap.add_argument("-o", "--out", type=Path, default=Path("out"))
    ap.add_argument("--pages", help="с единицы: '3', '5-9', '1,4,7-8'")
    ap.add_argument("--include-inline", action="store_true")
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--threads", type=int)
    ap.add_argument("--layout-model")
    ap.add_argument("--formula-model")
    ap.add_argument("-v", "--verbose", action="store_true")
    return ap


def main(argv: list[str] | None = None) -> int:
    """Точка входа CLI: разобрать аргументы, прогнать pipeline и записать артефакты.

    Возвращает код выхода (0 — успех, 2 — известная ошибка конфигурации/зависимостей).
    """
    args = _parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING, format="%(message)s")

    overrides = {k: v for k, v in {
        "device": args.device, "cpu_threads": args.threads,
        "layout_model": args.layout_model, "formula_model": args.formula_model,
    }.items() if v}
    config = Config(
        paddle=PaddleSettings(**overrides), pages=args.pages,
        include_inline=args.include_inline, out_dir=args.out,
    )

    try:
        result = run(args.path, config)
    except (NotImplementedError, ModelDependencyError, FileNotFoundError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    book = write_book_json(result.doc, config.out_dir)
    ir = write_ir_json(result.ir, config.out_dir)

    doc = result.doc
    print(f"{doc.stats['formulas']} формул (блоков MATH: {doc.stats['math_blocks']}), "
          f"на ревью: {doc.stats['needs_review']}")
    for f in doc.formulas:
        flag = "  [needs_review]" if f.prov.needs_review else ""
        num = f" ({f.number})" if f.number else ""
        print(f"  стр. {f.location.page.page_index + 1}{num}: {(f.latex or '')[:80]}{flag}")
    print(f"-> {book}\n-> {ir}")
    return 0
