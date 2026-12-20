"""open -> read -> extract -> assemble (architecture §6)."""
from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

from book_meta.artifacts import ArtifactStore
from book_meta.assemble import assemble
from book_meta.config import Config
from book_meta.extractors.run import extract_all
from book_meta.ingest import source_info
from book_meta.ir import BookIR
from book_meta.models.document import BookDocument
from book_meta.readers import get_layout, open_book
from book_meta.utils.render import PageRenderer, get_renderer


@dataclass
class BuildResult:
    """Результат прогона: `ir` (evidence источника) и `doc` (итоговый документ метаданных)."""

    ir: BookIR
    doc: BookDocument


def run(path: Path | str, config: Config) -> BuildResult:
    """Полный конвейер open -> read -> extract -> assemble (architecture §6, §11).

    Composition root создаёт один renderer/layout/source на прогон и закрывает их в `finally`.
    Для не-paged источников (EPUB) PDF renderer и layout не создаются.
    """
    t0 = time.perf_counter()
    info = source_info(path)  # заодно проверяет, что файл есть и формат известен
    renderer: PageRenderer | None = None
    source = None
    try:
        layout = None
        if info.format == "pdf":
            renderer = get_renderer(config.renderer)
            layout = get_layout(config.layout, config.paddle, renderer)
        source = open_book(path, layout=layout, renderer=renderer, pages=config.pages)
        ir = source.read_ir()
        artifacts = ArtifactStore(config.out_dir)
        extracted = extract_all(ir, source, config, artifacts=artifacts)
        doc = assemble(ir, extracted, info)
        doc.stats.update(
            elapsed_s=round(time.perf_counter() - t0, 2),
            layout_model=config.paddle.layout_model,
            formula_model=config.paddle.formula_model,
        )
        return BuildResult(ir, doc)
    finally:
        if source is not None:
            source.close()
        if renderer is not None:
            renderer.close()


def build(path: Path | str, config: Config) -> BookDocument:
    """Упрощённый вход конвейера: вернуть только `BookDocument`, без IR (удобно внешним вызовам)."""
    return run(path, config).doc
