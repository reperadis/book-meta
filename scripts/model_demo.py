"""Прогон модельной части на PDF: формулы -> LaTeX, плюс отладочные картинки с рамками.

    python scripts/model_demo.py book.pdf --pages 10-20 -o out.json --debug-dir debug
    python scripts/model_demo.py book.pdf --layout-model PP-DocLayout-M --threads 4

В debug-картинках: красные рамки — формулы, прошедшие правила; синие — убранные правилами (с именем правила);
серые — остальные регионы. В JSON для каждой формулы видно сырой вывод модели, сработавшие правила и проблемы.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PIL import ImageDraw  # noqa: E402

from book_meta.extractors.formulas.image_model import ModelRun, recognize_formulas  # noqa: E402
from book_meta.extractors.formulas.recognizers import get_recognizer  # noqa: E402
from book_meta.readers.layout_paddle import PaddleLayout  # noqa: E402
from book_meta.readers.layout_base import Region  # noqa: E402
from book_meta.utils.paddle_runtime import PaddleSettings  # noqa: E402
from book_meta.utils.pages import parse_page_spec  # noqa: E402
from book_meta.utils.render import get_renderer  # noqa: E402


def _settings_from_args(args: argparse.Namespace) -> PaddleSettings:
    """Собирает `PaddleSettings` из аргументов `model_demo.py`, передавая только заданные опции."""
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
    return PaddleSettings(**overrides)


def _region_box(region: Region, width: int, height: int) -> tuple[float, float, float, float]:
    """Переводит нормированный bbox региона в пиксели debug-картинки."""
    return (
        region.bbox.x0 * width,
        region.bbox.y0 * height,
        region.bbox.x1 * width,
        region.bbox.y1 * height,
    )


def _save_debug_images(
    pdf_path: str,
    run: ModelRun,
    renderer,
    layout: PaddleLayout,
    pages: list[int] | None,
    out_dir: Path,
    dpi: int,
) -> None:
    """Рисует по странице debug-PNG с рамками регионов, отброшенных правил и найденных формул."""
    out_dir.mkdir(parents=True, exist_ok=True)
    all_regions = layout.regions(pdf_path, pages)  # повторный прогон layout только ради картинок
    for page in sorted({region.page_index for region in all_regions}):
        img = renderer.render_page(pdf_path, page, dpi)
        width, height = img.size
        draw = ImageDraw.Draw(img)

        for region in all_regions:
            if region.page_index == page:
                draw.rectangle(_region_box(region, width, height), outline="gray", width=1)

        for hit in run.region_hits.get(page, []):
            for region in hit.removed:
                box = _region_box(region, width, height)
                draw.rectangle(box, outline="blue", width=3)
                draw.text((box[0] + 3, box[1] + 3), hit.rule, fill="blue")

        for formula in run.formulas:
            if formula.page_index == page:
                draw.rectangle(
                    (formula.bbox.x0 * width, formula.bbox.y0 * height,
                     formula.bbox.x1 * width, formula.bbox.y1 * height),
                    outline="red",
                    width=3,
                )
        img.save(out_dir / f"page_{page + 1:04d}.png")


def main() -> None:
    """Запускает модельный проход по PDF, сохраняет JSON с формулами и опционально debug-картинки."""
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("pdf")
    parser.add_argument("-o", "--out", default="model_demo.json")
    parser.add_argument("--pages", help="1-based: '3', '5-9', '1,4,7-8'")
    parser.add_argument("--debug-dir")
    parser.add_argument("--include-inline", action="store_true")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--threads", type=int)
    parser.add_argument("--layout-model")
    parser.add_argument("--formula-model")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    settings = _settings_from_args(args)
    renderer = get_renderer()
    layout = PaddleLayout(settings, renderer)
    pages = parse_page_spec(args.pages, renderer.page_count(args.pdf))

    run = recognize_formulas(
        args.pdf,
        layout=layout,
        recognizer=get_recognizer("paddle", settings),
        renderer=renderer,
        settings=settings,
        include_inline=args.include_inline,
        pages=pages,
    )

    result = [
        {
            "page": formula.page_index + 1,
            "bbox": formula.bbox.model_dump(),
            "latex": formula.latex,
            "raw_latex": formula.raw_latex,
            "confidence": formula.confidence,
            "layout_confidence": round(formula.layout_confidence, 3),
            "issues": formula.issues,
            "rules": [f"{hit.rule}: {hit.detail}" for hit in formula.hits],
        }
        for formula in run.formulas
    ]
    Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(result)} формул -> {args.out}")

    if args.debug_dir:
        _save_debug_images(
            args.pdf,
            run,
            renderer,
            layout,
            pages,
            Path(args.debug_dir),
            settings.layout_dpi,
        )


if __name__ == "__main__":
    main()
