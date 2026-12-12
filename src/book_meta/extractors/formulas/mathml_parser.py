"""Достать готовый LaTeX из MathML — дешёвая ветка каскада формул (architecture §3.3)."""
import re
from typing import Optional

def extract_latex_from_mathml(block_raw: dict) -> Optional[str]:
    """
    Извлекает готовый LaTeX из MathML.
    Если MathML нет или в нем нет аннотации — возвращает None.

    Используется каскадом (`from_tex_annotation`) до обращения к модели: готовый LaTeX
    надёжнее и не требует рендера.
    """
    mathml = block_raw.get("mathml")
    if not mathml:
        return None

    match = re.search(r'<annotation[^>]*encoding="[^"]*tex[^"]*"[^>]*>(.*?)</annotation>', mathml, re.DOTALL)
    
    if match:
        return match.group(1).strip()
        
    return None
