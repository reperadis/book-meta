"""Поиск готового LaTeX в TeX-аннотации внутри MathML."""
import re


def extract_latex_from_mathml(block_raw: dict) -> str | None:
    """Извлекает готовый LaTeX из MathML.

    Если MathML нет или в нём нет аннотации — возвращает None.
    """
    mathml = block_raw.get("mathml")
    if not mathml:
        return None

    match = re.search(
        r'<annotation[^>]*encoding="[^"]*tex[^"]*"[^>]*>(.*?)</annotation>',
        mathml,
        re.DOTALL,
    )
    
    if match:
        return match.group(1).strip()
        
    return None
