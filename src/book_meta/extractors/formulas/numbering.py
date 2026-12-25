"""Работа с номером формулы в LaTeX (`\\tag{...}` / `\\tag*{...}`)."""
import re

_TAG = re.compile(r"\\tag\*?\s*\{([^{}]+)\}")


def extract_tag_from_latex(latex: str) -> tuple[str, str | None]:
    """Ищет ``\\tag{...}`` или ``\\tag*{...}`` в строке LaTeX.

    Возвращает кортеж ``(latex_без_тега, номер_или_None)``.
    """
    matches = list(_TAG.finditer(latex))
    if not matches:
        return latex, None

    number = matches[0].group(1).strip()
    latex_clean = _TAG.sub("", latex).strip()
    return latex_clean, number
