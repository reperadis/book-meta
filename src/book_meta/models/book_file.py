"""Описание файла книги: проверка существования и поддерживаемого расширения."""
from __future__ import annotations

import hashlib
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator, model_validator

# Расширение -> формат. DjVu встречается как с расширением .djvu, так и .djv.
SUPPORTED_FORMATS: dict[str, str] = {
    ".pdf": "pdf",
    ".epub": "epub",
    ".djvu": "djvu",
    ".djv": "djvu",
}
_FORMATS = frozenset(SUPPORTED_FORMATS.values())


class BookFile(BaseModel):
    """Файл книги на диске.

    ``format`` и ``size`` выводятся из ``path``, но остаются обычными полями
    Pydantic: если их передать явно, ``__check_*``-валидаторы проверят
    согласованность с файлом. Все проверки выполняются при создании объекта,
    поэтому дальше по коду можно работать с уже валидным ``BookFile``.

    Attributes:
        path: Путь к файлу книги.
        format: Формат книги: ``pdf``, ``epub`` или ``djvu``.
        size: Размер файла в байтах.

    Raises:
        pydantic.ValidationError: Файл не существует, не является обычным файлом,
            расширение не поддерживается или поля противоречат файлу.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    path: Path = Field(description="Путь к файлу книги.")
    format: str = Field(description="Формат книги: pdf, epub или djvu.")
    size: int = Field(ge=0, description="Размер файла в байтах.")

    @model_validator(mode="before")
    @classmethod
    def __derive_fields(cls, data: object) -> object:
        """Вывести ``format`` и ``size`` из пути до проверки полей."""
        if not isinstance(data, dict) or data.get("path") is None:
            return data

        data = dict(data)
        path = Path(data["path"]).expanduser()
        data["path"] = path

        book_format = SUPPORTED_FORMATS.get(path.suffix.lower())
        if book_format is not None:
            data.setdefault("format", book_format)
        if path.is_file():
            data.setdefault("size", path.stat().st_size)
        return data

    @field_validator("path")
    @classmethod
    def __check_path(cls, value: Path) -> Path:
        """Проверить, что путь существует, ведёт на файл и имеет известное расширение."""
        if not value.exists():
            raise ValueError(f"Файл книги не найден: {value}")
        if not value.is_file():
            raise ValueError(f"Путь не является файлом: {value}")

        suffix = value.suffix.lower()
        if suffix not in SUPPORTED_FORMATS:
            supported = ", ".join(sorted(SUPPORTED_FORMATS))
            name = suffix or "<без расширения>"
            raise ValueError(
                f"Неподдерживаемое расширение {name!r}; поддерживаются: {supported}"
            )
        return value

    @field_validator("format")
    @classmethod
    def __check_format(cls, value: str) -> str:
        """Проверить, что формат входит в список поддерживаемых."""
        if value not in _FORMATS:
            supported = ", ".join(sorted(_FORMATS))
            raise ValueError(f"Неизвестный формат {value!r}; поддерживаются: {supported}")
        return value

    @field_validator("size")
    @classmethod
    def __check_size(cls, value: int, info: ValidationInfo) -> int:
        """Проверить неотрицательный размер и его совпадение с файлом."""
        path = info.data.get("path")
        if isinstance(path, Path) and path.is_file() and value != path.stat().st_size:
            raise ValueError(
                f"Размер {value} не совпадает с фактическим размером файла "
                f"({path.stat().st_size})"
            )
        return value

    @property
    def name(self) -> str:
        """Имя файла без каталога."""
        return self.path.name

    @property
    def extension(self) -> str:
        """Расширение файла в нижнем регистре, например ``.epub``."""
        return self.path.suffix.lower()

    def sha256(self) -> str:
        """Вычислить SHA-256 содержимого файла.

        Файл читается блоками по 1 МиБ, чтобы не загружать книгу в память целиком.
        """
        digest = hashlib.sha256()
        with self.path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def source_info(self) -> dict[str, str | int]:
        """Описать файл для поля ``BookDocument.source``."""
        return {
            "file": self.name,
            "sha256": self.sha256(),
            "format": self.format,
            "size": self.size,
        }
