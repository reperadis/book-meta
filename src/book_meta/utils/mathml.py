"""Преобразование LaTeX в MathML для итоговой модели ``Formula``."""
from __future__ import annotations

from latex2mathml.converter import convert


def latex_to_mathml(latex: str) -> str:
    """Преобразовать LaTeX в строку MathML.

    Args:
        latex: Формула в LaTeX без обёртки ``$$...$$`` и без ``\\tag{...}``.

    Returns:
        MathML-документ с корневым элементом ``<math>``.

    Raises:
        ValueError: LaTeX пуст или не может быть преобразован.
    """
    if not latex.strip():
        raise ValueError("нельзя преобразовать пустой LaTeX в MathML")
    try:
        return convert(latex)
    except Exception as exc:  # конвертер не имеет единого типа исключений
        raise ValueError(f"не удалось преобразовать LaTeX в MathML: {exc}") from exc
