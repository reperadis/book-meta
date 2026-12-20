"""Распознаватели «изображение формулы -> LaTeX» за общим интерфейсом (architecture §3.3).

Реализует `paddle` (PP-FormulaNet).
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Protocol

from book_meta.utils.paddle_runtime import PaddleSettings

NO_CONFIDENCE = math.nan  # если модель не отдаёт уверенность; итоговую оценку считает heuristics.latex


class RecognizerResultCountError(ValueError):
    """Recognizer вернул меньше или больше результатов, чем получил входов."""

    def __init__(self, expected: int, actual: int) -> None:
        self.expected = expected
        self.actual = actual
        super().__init__(f"распознаватель вернул {actual} результатов на {expected} входов")


class FormulaRecognizer(Protocol):
    """Контракт recognition «изображение формулы -> LaTeX» (architecture §3.2–3.3).

    Реализации взаимозаменяемы: каскад и `image_model` работают только через этот интерфейс.
    """
    name: str

    def recognize(self, png: bytes) -> tuple[str, float]:
        """PNG кропа -> (latex, confidence). confidence = NaN, если модель её не даёт."""
        ...


def recognize_many(recognizer: FormulaRecognizer, pngs: Sequence[bytes]) -> list[tuple[str, float]]:
    """Пакетное распознавание, если реализация его умеет, иначе по одному."""
    batch = getattr(recognizer, "recognize_batch", None)
    if batch is not None:
        return list(batch(pngs))
    return [recognizer.recognize(p) for p in pngs]


def get_recognizer(name: str = "paddle", settings: PaddleSettings | None = None) -> FormulaRecognizer:
    """Фабрика распознавателя по `Config.formula_recognizer`; тяжёлый импорт — ленивый."""
    if name == "paddle":
        from book_meta.extractors.formulas.recognizers.paddle import PaddleFormulaRecognizer  # noqa: PLC0415

        return PaddleFormulaRecognizer(settings)
    if name in {"docling", "pix2tex", "unimernet"}: # TODO: Я думаю нам одного Paddle достаточно будет.
        raise NotImplementedError(f"TODO: распознаватель {name!r} ещё не реализован")
    if name == "none":
        raise ValueError("formula_recognizer = none: распознавание отключено")
    raise ValueError(f"Неизвестный распознаватель: {name!r}")
