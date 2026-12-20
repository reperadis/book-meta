"""Ссылки на бинарные артефакты и общий контейнер assets элемента (architecture §9.1)."""
from __future__ import annotations

from pathlib import PurePosixPath

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ArtifactRef(BaseModel):
    """Относительная ссылка на файл результата; сами байты в JSON не попадают."""

    model_config = ConfigDict(extra="forbid")

    path: str
    media_type: str | None = None
    size_bytes: int | None = Field(default=None, ge=0)
    sha256: str | None = None

    @field_validator("path")
    @classmethod
    def _check_relative(cls, value: str) -> str:
        """Путь должен быть относительным и переносимым после перемещения output-каталога."""
        if not value or "\\" in value:
            raise ValueError("путь артефакта должен быть непустым POSIX-путём")
        path = PurePosixPath(value)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("путь артефакта должен быть относительным и без '..'")
        return path.as_posix()


class ElementAssets(BaseModel):
    """Ссылки на бинарные файлы элемента книги (crop/preview/original/svg)."""

    model_config = ConfigDict(extra="forbid")

    original: ArtifactRef | None = None
    svg: ArtifactRef | None = None
    preview_png: ArtifactRef | None = None
    crop_png: ArtifactRef | None = None
