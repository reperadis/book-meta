"""Тесты итоговой модели `Formula` и правил проверки её полей."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from book_meta.models.formula import Formula
from book_meta.utils.mathml import latex_to_mathml

MATHML = '<math xmlns="http://www.w3.org/1998/Math/MathML"><mi>x</mi></math>'


def test_formula_contains_only_final_fields():
    """Итоговая формула состоит из названия, страницы, MathML и номера."""
    formula = Formula(
        title="Теорема Пифагора",
        page=17,
        mathml=MATHML,
        number="2.3",
    )

    assert formula.model_dump() == {
        "title": "Теорема Пифагора",
        "page": 17,
        "mathml": MATHML,
        "number": "2.3",
    }


def test_formula_allows_missing_optional_fields():
    """Название и номер не обязательны для каждой формулы."""
    formula = Formula(page=1, mathml=MATHML)

    assert formula.title is None
    assert formula.number is None


def test_formula_requires_page():
    """Страница у формулы есть всегда, `None` недопустим."""
    with pytest.raises(ValidationError):
        Formula(page=None, mathml=MATHML)
    with pytest.raises(ValidationError):
        Formula(mathml=MATHML)


@pytest.mark.parametrize("page", [0, -1])
def test_formula_page_starts_from_one(page):
    """Номер страницы — человеческий, поэтому нумерация начинается с 1."""
    with pytest.raises(ValidationError):
        Formula(page=page, mathml=MATHML)


def test_formula_requires_mathml():
    """Без MathML формула не является итоговым результатом."""
    with pytest.raises(ValidationError):
        Formula(page=1)


@pytest.mark.parametrize(
    "mathml",
    [
        "",
        "not xml",
        "<math><mi>x</mi></math>",
        '<math xmlns="http://www.w3.org/1998/Math/MathML"></math>',
    ],
)
def test_formula_rejects_invalid_mathml(mathml):
    """MathML должен быть XML-документом с корнем MathML и выражением."""
    with pytest.raises(ValidationError):
        Formula(page=1, mathml=mathml)


def test_formula_normalizes_number():
    """Внешние скобки вокруг номера убираются."""
    formula = Formula(page=1, mathml=MATHML, number="(2.3)")

    assert formula.number == "2.3"


@pytest.mark.parametrize("number", ["", "()", "2..3", "2 3"])
def test_formula_rejects_invalid_number(number):
    """Номер не может быть пустым или содержать посторонние символы."""
    with pytest.raises(ValidationError):
        Formula(page=1, mathml=MATHML, number=number)


def test_formula_rejects_unknown_fields():
    """Служебные поля не попадают в итоговую модель."""
    with pytest.raises(ValidationError):
        Formula(page=1, mathml=MATHML, latex="x")


def test_formula_serializes_to_json():
    """Формула сериализуется в JSON без служебных обёрток."""
    formula = Formula(page=1, mathml=MATHML, number="1.1")

    assert formula.model_dump_json() == (
        '{"title":null,"page":1,"mathml":"<math xmlns=\\"http://www.w3.org/1998/Math/MathML\\">'
        '<mi>x</mi></math>","number":"1.1"}'
    )


def test_latex_to_mathml_returns_valid_formula():
    """Конвертер из модельного LaTeX даёт MathML, проходящий проверку `Formula`."""
    formula = Formula(page=1, mathml=latex_to_mathml("E = mc^{2}"))

    assert formula.mathml.startswith('<math xmlns="http://www.w3.org/1998/Math/MathML"')
    assert "<msup>" in formula.mathml
