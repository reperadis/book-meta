"""book-meta book.pdf -o out/ [--pages 5-9] [--threads 4] ...  ->  out/book.json + out/ir.json"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from book_meta.config import Config
from book_meta.exporters import write_book_json, write_ir_json
from book_meta.models.formula import Formula
from book_meta.pipeline import run
from book_meta.utils.paddle_runtime import ModelDependencyError, PaddleSettings


def _parser() -> argparse.ArgumentParser:
    """Создаёт парсер аргументов командной строки."""
    parser = argparse.ArgumentParser(prog="book-meta", description=__doc__)
    parser.add_argument("path", type=Path, help="PDF (EPUB и DjVu пока заглушки)")
    parser.add_argument("-o", "--out", type=Path, default=Path("out"))
    parser.add_argument("--pages", help="с единицы: '3', '5-9', '1,4,7-8'")
    parser.add_argument("--include-inline", action="store_true")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--threads", type=int)
    parser.add_argument("--layout-model")
    parser.add_argument("--formula-model")
    parser.add_argument("-v", "--verbose", action="store_true")
    return parser


def _config_from_args(args: argparse.Namespace) -> Config:
    """Собирает `Config` из аргументов CLI, передавая в `PaddleSettings` только заданные опции."""
    overrides = {
        key: value
        for key, value in {
            "device": args.device,
            "cpu_threads": args.threads,
            "layout_model": args.layout_model,
            "formula_model": args.formula_model,
        }.items()
        if value
    }
    return Config(
        paddle=PaddleSettings(**overrides),
        pages=args.pages,
        include_inline=args.include_inline,
        out_dir=args.out,
    )


def _formula_status(formula: Formula) -> str:
    """Форматирует одну строку сводки по формуле для вывода в консоль."""
    flag = "  [needs_review]" if formula.prov.needs_review else ""
    number = f" ({formula.number})" if formula.number else ""
    page = formula.location.page.page_index + 1
    return f"  стр. {page}{number}: {(formula.latex or '')[:80]}{flag}"


def main(argv: list[str] | None = None) -> int:
    """Точка входа CLI: разбирает аргументы, запускает pipeline, пишет JSON и печатает сводку."""
    args = _parser().parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(message)s",
    )
    config = _config_from_args(args)

    try:
        result = run(args.path, config)
    except (NotImplementedError, ModelDependencyError, FileNotFoundError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    book_path = write_book_json(result.doc, config.out_dir)
    ir_path = write_ir_json(result.ir, config.out_dir)

    doc = result.doc
    print(
        f"{doc.stats['formulas']} формул (блоков MATH: {doc.stats['math_blocks']}), "
        f"на ревью: {doc.stats['needs_review']}"
    )
    for formula in doc.formulas:
        print(_formula_status(formula))
    print(f"-> {book_path}\n-> {ir_path}")
    return 0
