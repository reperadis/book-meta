"""Положение элемента: страница/поток, bbox, вертикальная зона (domain-model §3)."""
from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Rect(BaseModel):
    """Нормированные координаты 0..1, начало - левый верхний угол страницы."""

    model_config = ConfigDict(extra="forbid")

    x0: float = Field(ge=0, le=1)
    y0: float = Field(ge=0, le=1)
    x1: float = Field(ge=0, le=1)
    y1: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def _check_order(self) -> "Rect":
        """Проверить, что левый верхний угол не правее/ниже правого нижнего."""
        if self.x0 > self.x1 or self.y0 > self.y1:
            raise ValueError("координаты Rect должны удовлетворять x0 <= x1 и y0 <= y1")
        return self

    @property
    def cx(self) -> float:
        """X-координата центра прямоугольника."""
        return (self.x0 + self.x1) / 2

    @property
    def cy(self) -> float:
        """Y-координата центра прямоугольника."""
        return (self.y0 + self.y1) / 2

    @property
    def w(self) -> float:
        """Ширина прямоугольника."""
        return self.x1 - self.x0

    @property
    def h(self) -> float:
        """Высота прямоугольника."""
        return self.y1 - self.y0


class VerticalZone(StrEnum):
    """Вертикальная зона страницы: верхняя/средняя/нижняя треть (domain-model §3.2)."""

    TOP = "top"
    MIDDLE = "middle"
    BOTTOM = "bottom"


def vertical_zone_of(bbox: Rect) -> VerticalZone:
    """Определить зону по вертикальному центру bbox: [0,1/3) top, [1/3,2/3) middle, [2/3,1] bottom."""
    cy = bbox.cy
    if cy < 1 / 3:
        return VerticalZone.TOP
    if cy < 2 / 3:
        return VerticalZone.MIDDLE
    return VerticalZone.BOTTOM


class Zone(StrEnum):
    """Девять зон страницы (3x3) плюс `FULL_PAGE`; используется для геометрических эвристик."""

    TOP_LEFT = "top_left"
    TOP = "top"
    TOP_RIGHT = "top_right"
    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"
    BOTTOM_LEFT = "bottom_left"
    BOTTOM = "bottom"
    BOTTOM_RIGHT = "bottom_right"
    FULL_PAGE = "full_page"


# Человекочитаемые названия зон — для отчётов и review.
ZONE_RU = {
    Zone.TOP_LEFT: "левый верхний угол",
    Zone.TOP: "сверху",
    Zone.TOP_RIGHT: "правый верхний угол",
    Zone.LEFT: "слева",
    Zone.CENTER: "по центру",
    Zone.RIGHT: "справа",
    Zone.BOTTOM_LEFT: "левый нижний угол",
    Zone.BOTTOM: "снизу",
    Zone.BOTTOM_RIGHT: "правый нижний угол",
    Zone.FULL_PAGE: "на всю страницу",
}


def zone_of(b: Rect, wide: float = 0.7, tall: float = 0.7) -> Zone:
    """Отнести bbox к зоне страницы: широкая и высокая рамка — `FULL_PAGE`, иначе ячейка сетки 3x3."""
    if b.w > wide and b.h > tall:
        return Zone.FULL_PAGE
    col = 1 if b.w > wide else min(int(b.cx * 3), 2)     # 0=left 1=center 2=right
    row = 1 if b.h > tall else min(int(b.cy * 3), 2)     # 0=top  1=middle 2=bottom
    grid = [
        [Zone.TOP_LEFT, Zone.TOP, Zone.TOP_RIGHT],
        [Zone.LEFT, Zone.CENTER, Zone.RIGHT],
        [Zone.BOTTOM_LEFT, Zone.BOTTOM, Zone.BOTTOM_RIGHT],
    ]
    return grid[row][col]


class PageKind(StrEnum):
    """Тип страничной проекции (domain-model §3.3, ADR 0002)."""

    PHYSICAL = "physical"
    PAGE_LIST = "page_list"
    FIXED_LAYOUT = "fixed_layout"
    SYNTHETIC = "synthetic"


class PageAnchor(BaseModel):
    """Привязка к странице: индекс проекции, порядковый номер, печатная метка, тип и bbox."""

    model_config = ConfigDict(extra="forbid")

    page_index: int = Field(ge=0)
    page_number: int = Field(ge=1)
    printed_label: str | None = None
    kind: PageKind = PageKind.PHYSICAL
    bbox: Rect | None = None

    @model_validator(mode="before")
    @classmethod
    def _derive_page_number(cls, data: object) -> object:
        """Если передан только `page_index`, вывести `page_number = page_index + 1`."""
        if isinstance(data, dict) and "page_number" not in data and "page_index" in data:
            data = dict(data)
            try:
                data["page_number"] = int(data["page_index"]) + 1
            except (TypeError, ValueError):
                pass
        return data


class FlowAnchor(BaseModel):
    """Привязка к потоку EPUB, когда физической страницы нет (domain-model §3.4)."""

    model_config = ConfigDict(extra="forbid")

    spine_index: int = Field(ge=0)
    href: str
    dom_path: str | None = None
    epub_cfi: str | None = None
    char_offset: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _check_href(self) -> "FlowAnchor":
        """`href` — относительный идентификатор ресурса, а не абсолютный путь/выход из архива."""
        if not self.href or self.href.startswith(("/", "\\")):
            raise ValueError("FlowAnchor.href должен быть относительным")
        parts = self.href.replace("\\", "/").split("/")
        if ".." in parts:
            raise ValueError("FlowAnchor.href не должен содержать '..'")
        return self


class Location(BaseModel):
    """Где элемент находится в книге: блок IR, глава, страница или поток EPUB.

    `vertical_zone` вычисляется по `page.bbox.cy`, если bbox доступен; для принятого
    доменного элемента наличие page anchor и зоны проверяет `LocatedElement`.
    """

    model_config = ConfigDict(extra="forbid")

    block_idx: int | None = Field(default=None, ge=0)
    order: int | None = Field(default=None, ge=0)
    chapter_path: list[str] = Field(default_factory=list)
    page: PageAnchor | None = None
    flow: FlowAnchor | None = None
    vertical_zone: VerticalZone | None = None
    progress: float | None = Field(default=None, ge=0, le=1)

    @model_validator(mode="after")
    def _derive_zone(self) -> "Location":
        """Вывести вертикальную зону из bbox и проверить согласованность явного значения."""
        if self.page is not None and self.page.bbox is not None:
            computed = vertical_zone_of(self.page.bbox)
            if self.vertical_zone is None:
                self.vertical_zone = computed
            elif self.vertical_zone != computed:
                raise ValueError(
                    f"vertical_zone={self.vertical_zone.value!r} не совпадает с зоной "
                    f"bbox.cy ({computed.value!r})"
                )
        return self
