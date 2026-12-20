"""Хранилище бинарных артефактов результата (architecture §9.1)."""
from __future__ import annotations

import hashlib
import mimetypes
import re
from pathlib import Path

from book_meta.models.artifacts import ArtifactRef

_SAFE = re.compile(r"[^A-Za-z0-9._-]+")


def _safe_component(value: str) -> str:
    """Оставить безопасное имя компонента пути без каталогов и `..`."""
    cleaned = _SAFE.sub("_", value).strip("._")
    if not cleaned or cleaned in {".", ".."}:
        raise ValueError(f"некорректное имя артефакта: {value!r}")
    return cleaned


class ArtifactStore:
    """Пишет артефакты в `<out_dir>/assets/<kind>/` и возвращает относительные ссылки.

    В `BookDocument` попадают только `ArtifactRef`; байты остаются на диске.
    """

    def __init__(self, out_dir: str | Path) -> None:
        """`out_dir` — корневой каталог результата, относительно которого строятся ссылки."""
        self.root = Path(out_dir)

    def put(self, data: bytes, kind: str, suggested_name: str) -> ArtifactRef:
        """Сохранить байты и вернуть относительную ссылку; ошибка записи пробрасывается."""
        safe_kind = _safe_component(kind)
        name = _safe_component(Path(suggested_name).name)
        directory = self.root / "assets" / safe_kind
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / name
        target.write_bytes(data)
        relative = target.relative_to(self.root).as_posix()
        media_type = mimetypes.guess_type(name)[0] or "application/octet-stream"
        return ArtifactRef(
            path=relative,
            media_type=media_type,
            size_bytes=len(data),
            sha256=hashlib.sha256(data).hexdigest(),
        )
