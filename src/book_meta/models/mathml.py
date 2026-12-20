"""Валидация MathML: безопасный XML-разбор и проверка выражения (domain-model §8, formulas.md §6)."""
from __future__ import annotations

import xml.etree.ElementTree as ET

MATHML_NAMESPACE = "http://www.w3.org/1998/Math/MathML"
_MATHML_ROOT = f"{{{MATHML_NAMESPACE}}}math"
_ANNOTATION_TAGS = {
    f"{{{MATHML_NAMESPACE}}}annotation",
    f"{{{MATHML_NAMESPACE}}}annotation-xml",
}


def _has_expression(element: ET.Element) -> bool:
    """Есть ли в дереве (кроме annotation) непустое текстовое выражение."""
    if element.tag in _ANNOTATION_TAGS:
        return False
    if (element.text or "").strip():
        return True
    return any(_has_expression(child) for child in element)


def validate_mathml(value: str) -> str:
    """Проверить MathML и вернуть его без изменений.

    Требования: well-formed XML, корень `<math>` в MathML namespace, непустое выражение,
    отсутствие DOCTYPE/ENTITY. Ошибка -> ValueError.
    """
    if not isinstance(value, str) or not value.strip():
        raise ValueError("MathML не может быть пустым")
    upper = value.upper()
    if "<!DOCTYPE" in upper or "<!ENTITY" in upper:
        raise ValueError("MathML не должен содержать DOCTYPE/ENTITY")
    try:
        root = ET.fromstring(value)
    except ET.ParseError as exc:
        raise ValueError(f"некорректный XML: {exc}") from exc
    if root.tag != _MATHML_ROOT:
        raise ValueError(
            "корневой элемент должен быть <math> в пространстве имён "
            f"{MATHML_NAMESPACE}"
        )
    if len(root) == 0 or not _has_expression(root):
        raise ValueError("MathML не содержит выражения")
    return value
