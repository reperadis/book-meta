"""Итоговое представление распознанной формулы в ``BookDocument``."""
<<<<<<< HEAD

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
=======
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import final

from pydantic import BaseModel, ConfigDict, Field, field_validator

# MathML всегда живёт в этом пространстве имён; корнем формулы должен быть <math>.
MATHML_NAMESPACE = "http://www.w3.org/1998/Math/MathML"
_MATHML_ROOT = f"{{{MATHML_NAMESPACE}}}math"

# Номер может быть числом ("2.3"), буквенным ("A.1") или смешанным ("1.2a").
_NUMBER = re.compile(r"[0-9A-Za-zА-Яа-я]+(?:[.\-][0-9A-Za-zА-Яа-я]+)*")
>>>>>>> d32c236 (Simplify final Formula to title, page, MathML and number)

from pydantic import BaseModel, ConfigDict, Field, field_validator

# MathML всегда живёт в этом пространстве имён; корнем формулы должен быть <math>.
MATHML_NAMESPACE = "http://www.w3.org/1998/Math/MathML"
_MATHML_ROOT = f"{{{MATHML_NAMESPACE}}}math"

# Номер может быть числом ("2.3"), буквенным ("A.1") или смешанным ("1.2a").
_NUMBER = re.compile(r"[0-9A-Za-zА-Яа-я]+(?:[.\-][0-9A-Za-zА-Яа-я]+)*")

<<<<<<< HEAD

class Formula(BaseModel):
    """Объект формулы

=======
@final
class Formula(BaseModel):
    """Конечная формула книги — только итоговые данные, без служебных полей.

    Каждое поле проверяется собственным методом ``__check_*``, привязанным к полю
    через ``@field_validator``. Так синтаксис формулы и допустимые значения
    проверяются при создании объекта, а не где-то в глубине конвейера.

>>>>>>> d32c236 (Simplify final Formula to title, page, MathML and number)
    Attributes:
        title: Название формулы или теоремы, если его удалось определить.
        page: Номер страницы книги, начиная с 1. У формулы всегда есть страница.
        mathml: Формула в формате MathML (корневой элемент ``<math>``).
        number: Номер формулы в книге, например ``"2.3"``; ``None`` для
            ненумерованных формул.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

<<<<<<< HEAD
    title: str | None = Field(
        default=None, max_length=500, description="Название формулы или теоремы."
    )
    page: int = Field(
        strict=True, ge=1, description="Номер страницы книги, начиная с 1."
    )
    mathml: str = Field(description="Формула в формате MathML.")
    number: str | None = Field(
        default=None, description="Номер формулы в книге, например '2.3'."
    )
=======
    title: str | None = Field(default=None, max_length=500, description="Название формулы или теоремы.")
    page: int = Field(strict=True, ge=1, description="Номер страницы книги, начиная с 1.")
    mathml: str = Field(description="Формула в формате MathML.")
    number: str | None = Field(default=None, description="Номер формулы в книге, например '2.3'.")
>>>>>>> d32c236 (Simplify final Formula to title, page, MathML and number)

    @field_validator("title")
    @classmethod
    def __check_title(cls, value: str | None) -> str | None:
        """Проверить название: ``None`` допустим, пустая строка — нет."""
        if value is None:
            return None
<<<<<<< HEAD
        if value == "":
=======
        if not value:
>>>>>>> d32c236 (Simplify final Formula to title, page, MathML and number)
            raise ValueError("название формулы не может быть пустым")
        return value

    @field_validator("page")
    @classmethod
    def __check_page(cls, value: int) -> int:
        """Проверить номер страницы: страницы нумеруются с 1."""
        if value < 1:
            raise ValueError("номер страницы должен быть не меньше 1")
        return value

    @field_validator("mathml")
    @classmethod
    def __check_mathml(cls, value: str) -> str:
        """Проверить, что значение является XML-документом MathML с выражением."""
        if not value:
            raise ValueError("MathML не может быть пустым")
        try:
            root = ET.fromstring(value)
        except ET.ParseError as exc:
            raise ValueError(f"некорректный XML: {exc}") from exc
        if root.tag != _MATHML_ROOT:
            raise ValueError(
                "корневой элемент должен быть <math> в пространстве имён "
                f"{MATHML_NAMESPACE}"
            )
        if len(root) == 0:
            raise ValueError("MathML не содержит выражения")
        return value

    @field_validator("number")
    @classmethod
    def __check_number(cls, value: str | None) -> str | None:
        """Проверить и нормализовать номер формулы, убрав внешние скобки."""
        if value is None:
            return None
        normalized = value.strip().strip("()")
        if not _NUMBER.fullmatch(normalized):
            raise ValueError(
                "номер формулы должен состоять из цифр, букв, точек или дефисов"
            )
        return normalized
