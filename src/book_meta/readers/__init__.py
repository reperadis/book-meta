"""`open_book`: формат -> `BookSource`. Тяжёлые зависимости импортируются лениво."""
from __future__ import annotations

from pathlib import Path

from book_meta.ingest import detect_format
from book_meta.readers.base import BookSource
from book_meta.readers.layout_base import LayoutAdapter
from book_meta.utils.paddle_runtime import PaddleSettings
from book_meta.utils.render import PageRenderer


def get_layout(name: str = "paddle", settings: PaddleSettings | None = None,
               renderer: PageRenderer | None = None) -> LayoutAdapter:
    """Создать LayoutAdapter по имени (пока только "paddle"); тяжёлый импорт — ленивый."""
    if name == "paddle":
        from book_meta.readers.layout_paddle import PaddleLayout  # noqa: PLC0415

        return PaddleLayout(settings, renderer)
    raise ValueError(f"Неизвестный layout: {name!r}")


def open_book(path: Path | str, *, layout: LayoutAdapter | None = None,
              renderer: PageRenderer | None = None, pages: str | None = None) -> BookSource:
    """Стадия `open`: определить формат и вернуть `BookSource` для PDF, EPUB или DjVu.

    `layout`, `renderer` и `pages` можно передать снаружи, чтобы переиспользовать уже созданные
    объекты и ограничить набор страниц; иначе источник создаст зависимости сам.
    """
    fmt = detect_format(path)
    if fmt == "pdf":
        from book_meta.readers.pdf import PdfSource  # noqa: PLC0415
        from book_meta.utils.render import get_renderer  # noqa: PLC0415

        renderer = renderer or get_renderer()
        return PdfSource(
            path,
            layout=layout or get_layout(renderer=renderer),
            renderer=renderer,
            pages=pages,
        )

    if fmt == "epub":
        from book_meta.readers.epub import EpubSource  # noqa: PLC0415

        return EpubSource(path)

    from book_meta.readers.djvu import DjvuSource  # noqa: PLC0415

    return DjvuSource(path)


__all__ = ["BookSource", "get_layout", "open_book"]
