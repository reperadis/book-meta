"""Стадия extract: BookIR + источник -> Extracted."""
from __future__ import annotations

from book_meta.artifacts import ArtifactStore
from book_meta.config import Config
from book_meta.extractors.formulas import cascade
from book_meta.ir import BookIR
from book_meta.models.extracted import Extracted
from book_meta.readers.base import BookSource


def extract_all(
    ir: BookIR,
    source: BookSource,
    config: Config,
    *,
    artifacts: ArtifactStore | None = None,
) -> Extracted:
    """Стадия extract: прогнать все распознаватели над `BookIR` и собрать результаты.

    `source` даёт доступ к evidence через capabilities, `config` — выбор моделей,
    `artifacts` — хранилище бинарных результатов (crops). Файл заново не открывается.
    """
    formulas = cascade.extract(ir, source, config, artifacts=artifacts)
    return Extracted(
        formulas=formulas.formulas,
        issues=list(formulas.issues),
        # TODO: figures, tables, covers, bibliography (P2/P4)
    )
