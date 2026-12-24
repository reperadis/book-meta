"""FormulaRecognizer на PP-FormulaNet (PaddleOCR 3.x), работает на CPU."""
from __future__ import annotations

import io
import logging
from collections.abc import Sequence

from PIL import Image

from book_meta.extractors.formulas.recognizers import NO_CONFIDENCE
from book_meta.utils.paddle_runtime import (
    PaddleSettings,
    common_kwargs,
    import_paddleocr,
    png_to_bgr,
    result_data,
)

log = logging.getLogger(__name__)

MIN_SIDE_PX = 8  # кроп меньше - модель на нём не работает, возвращаем пустую строку


class PaddleFormulaRecognizer:
    """Распознаватель формул на PP-FormulaNet; модель загружается лениво при первом вызове."""

    name = "paddle"

    def __init__(self, settings: PaddleSettings | None = None, model=None):
        self.settings = settings or PaddleSettings()
        self._model = model  # можно подставить заглушку в тестах

    @property
    def model(self):
        """Лениво создаёт модель `FormulaRecognition` с параметрами из `PaddleSettings`."""
        if self._model is None:
            settings = self.settings
            kwargs = {**common_kwargs(settings), "model_name": settings.formula_model}
            if settings.formula_model_dir:
                kwargs["model_dir"] = str(settings.formula_model_dir)
            self._model = import_paddleocr().FormulaRecognition(**kwargs)
        return self._model

    def recognize(self, png: bytes) -> tuple[str, float]:
        """Распознаёт один PNG-кроп, делегируя в `recognize_batch`."""
        return self.recognize_batch([png])[0]

    def recognize_batch(self, pngs: Sequence[bytes]) -> list[tuple[str, float]]:
        """Распознаёт пачку PNG: слишком маленькие кропы пропускает, остальные шлёт чанками."""
        results: list[tuple[str, float]] = [("", NO_CONFIDENCE)] * len(pngs)
        valid_indices: list[int] = []
        for index, png in enumerate(pngs):
            width, height = Image.open(io.BytesIO(png)).size
            if min(width, height) >= MIN_SIDE_PX:
                valid_indices.append(index)
            else:
                log.warning("crop %dx%d слишком мал, пропущен", width, height)

        batch_size = max(1, self.settings.formula_batch_size)
        for start in range(0, len(valid_indices), batch_size):
            chunk = valid_indices[start:start + batch_size]
            images = [png_to_bgr(pngs[index]) for index in chunk]
            predictions = self.model.predict(images, batch_size=batch_size)
            for index, prediction in zip(chunk, predictions):
                results[index] = (str(result_data(prediction).get("rec_formula", "")), NO_CONFIDENCE)
        return results
