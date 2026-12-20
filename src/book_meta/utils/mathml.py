"""Преобразование LaTeX в MathML для итоговой модели ``Formula``."""
from __future__ import annotations

from latex2mathml.converter import convert

from book_meta.models.mathml import validate_mathml


def latex_to_mathml(latex: str) -> str:
    """Преобразовать LaTeX в валидный MathML.

    Args:
        latex: Формула в LaTeX без обёртки ``$$...$$`` и без ``\\tag{...}``.

    Returns:
        MathML-документ с корневым элементом ``<math>`` в MathML namespace.

    Raises:
        ValueError: LaTeX пуст, не может быть преобразован или результат не проходит
            валидацию MathML.
    """
    if not latex.strip():
        raise ValueError("нельзя преобразовать пустой LaTeX в MathML")
    try:
        mathml = convert(latex)
    except Exception as exc:  # конвертер не имеет единого типа исключений
        raise ValueError(f"не удалось преобразовать LaTeX в MathML: {exc}") from exc
    return validate_mathml(mathml)
