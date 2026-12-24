"""Каркас эвристик: правила регистрируются декоратором и применяются по порядку.

Три вида правил:
  * region_rule  - получает список регионов страницы, возвращает (отфильтрованный/изменённый) список;
  * latex_rule   - получает LaTeX от модели, возвращает исправленный LaTeX;
  * latex_check  - ничего не меняет, возвращает текст проблемы или None. Проблемы снижают confidence.

Каждое сработавшее правило оставляет `RuleHit` (что и где изменилось) - по ним видно, какое правило
что испортило. Ошибка внутри правила не роняет прогон по книге (кроме `strict=True`, он нужен тестам).

Добавить правило:

    from book_meta.rules import latex_rule

    @latex_rule("fix_my_case", order=50)
    def fix_my_case(latex: str, ctx) -> str:
        return latex.replace("\\\\mathbb{R}", "\\\\mathbb R")

Правило с тем же именем заменяет уже зарегистрированное (так можно переопределить стандартное).
Выключить правило: `default_rules(disabled=["drop_inline_formulas"])`.
"""
from __future__ import annotations

import logging
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from book_meta.readers.layout_base import Region

log = logging.getLogger(__name__)


class Kind(StrEnum):
    REGIONS = "regions"
    LATEX = "latex"
    CHECK = "check"


@dataclass
class PageContext:
    """Контекст страницы для `region_rule`: индекс страницы и исходный список регионов."""

    page_index: int
    regions: list[Region]            # все регионы страницы до применения правил


@dataclass
class LatexContext:
    """Контекст для `latex_rule`/`latex_check`: размер кропа, регион и номер из `\\tag`."""

    width_px: int | None = None      # размер кропа
    height_px: int | None = None
    region: Region | None = None
    formula_number: str | None = None
    formula_number_raw: str | None = None


@dataclass(frozen=True)
class RuleHit:
    """Запись о сработавшем правиле: имя, вид, описание изменения и удалённые регионы."""

    rule: str
    kind: Kind
    detail: str = ""
    removed: tuple[Region, ...] = field(default=(), compare=False)


RegionRule = Callable[[list[Region], PageContext], list[Region]]
LatexRule = Callable[[str, LatexContext], str]
LatexCheck = Callable[[str, LatexContext], str | None]


@dataclass(frozen=True)
class _Entry:
    name: str
    kind: Kind
    order: int
    fn: Callable[..., Any]


def _short(s: str, n: int = 80) -> str:
    """Обрезает строку для `RuleHit.detail`, чтобы лог не разрастался."""
    return s if len(s) <= n else s[: n - 1] + "…"


class RuleSet:
    """Упорядоченный набор правил трёх видов с возможностью отключать и переопределять их по имени."""

    def __init__(self, entries: Iterable[_Entry] = (), disabled: Iterable[str] = (), strict: bool = False):
        self._entries: dict[str, _Entry] = {e.name: e for e in entries}
        self.disabled = set(disabled)
        self.strict = strict

    # регистрация
    def add(self, name: str, kind: Kind, fn: Callable[..., Any], order: int = 100) -> None:
        """Добавляет правило; правило с тем же именем заменяет старое."""
        self._entries[name] = _Entry(name, kind, order, fn)

    def derive(self, disabled: Iterable[str] = (), strict: bool = False) -> RuleSet:
        """Создаёт новый `RuleSet` с теми же правилами, но своими `disabled` и `strict`."""
        return RuleSet(self._entries.values(), disabled, strict)

    def names(self, kind: Kind | None = None) -> list[str]:
        """Возвращает имена зарегистрированных (или активных для указанного вида) правил."""
        entries = self._active(kind) if kind is not None else self._entries.values()
        return [e.name for e in entries]

    def _active(self, kind: Kind | None) -> list[_Entry]:
        """Фильтрует правила по виду, исключает отключённые и сортирует по `order`."""
        entries = [
            e for e in self._entries.values()
            if e.name not in self.disabled and (kind is None or e.kind == kind)
        ]
        return sorted(entries, key=lambda e: e.order)

    def _call(self, entry: _Entry, *args: Any) -> tuple[Any | None, str | None]:
        """Вызывает правило, превращая исключение в текст ошибки (или пробрасывая его в `strict`)."""
        try:
            return entry.fn(*args), None
        except Exception as exc:  # noqa: BLE001 - правила пишутся быстро, прогон книги не должен падать
            if self.strict:
                raise
            log.exception("rule %s failed", entry.name)
            return None, f"ошибка правила: {exc!r}"

    # применение
    def apply_regions(self, regions: list[Region], ctx: PageContext) -> tuple[list[Region], list[RuleHit]]:
        """Последовательно применяет `region_rule` к списку регионов и возвращает результат и `RuleHit`."""
        hits: list[RuleHit] = []
        current = list(regions)
        for entry in self._active(Kind.REGIONS):
            updated, error = self._call(entry, list(current), ctx)
            if error:
                hits.append(RuleHit(entry.name, Kind.REGIONS, error))
                continue
            removed = tuple(r for r in current if r not in updated)
            added = [r for r in updated if r not in current]
            if removed or added:
                hits.append(RuleHit(
                    entry.name, Kind.REGIONS,
                    f"убрано {len(removed)}, добавлено/изменено {len(added)}",
                    removed,
                ))
            current = updated
        return current, hits

    def apply_latex(self, latex: str, ctx: LatexContext) -> tuple[str, list[RuleHit]]:
        """Прогоняет LaTeX через `latex_rule` по порядку и возвращает новый текст и список сработавших правил."""
        hits: list[RuleHit] = []
        current = latex
        for entry in self._active(Kind.LATEX):
            updated, error = self._call(entry, current, ctx)
            if error:
                hits.append(RuleHit(entry.name, Kind.LATEX, error))
                continue
            if updated != current:
                hits.append(RuleHit(entry.name, Kind.LATEX, f"{_short(current)!r} -> {_short(updated)!r}"))
                current = updated
        return current, hits

    def check_latex(self, latex: str, ctx: LatexContext) -> list[str]:
        """Запускает `latex_check` и возвращает отформатированные сообщения о проблемах."""
        issues: list[str] = []
        for entry in self._active(Kind.CHECK):
            message, error = self._call(entry, latex, ctx)
            if error:
                issues.append(f"{entry.name}: {error}")
            elif message:
                issues.append(f"{entry.name}: {message}")
        return issues


REGISTRY = RuleSet()


def region_rule(name: str, *, order: int = 100):
    """Декоратор: регистрирует правило над списком регионов в глобальном `REGISTRY`."""
    def decorate(fn: RegionRule) -> RegionRule:
        REGISTRY.add(name, Kind.REGIONS, fn, order)
        return fn
    return decorate


def latex_rule(name: str, *, order: int = 100):
    """Декоратор: регистрирует правило, преобразующее LaTeX, в глобальном `REGISTRY`."""
    def decorate(fn: LatexRule) -> LatexRule:
        REGISTRY.add(name, Kind.LATEX, fn, order)
        return fn
    return decorate


def latex_check(name: str, *, order: int = 100):
    """Декоратор: регистрирует проверку LaTeX (не меняет строку) в глобальном `REGISTRY`."""
    def decorate(fn: LatexCheck) -> LatexCheck:
        REGISTRY.add(name, Kind.CHECK, fn, order)
        return fn
    return decorate


def default_rules(disabled: Iterable[str] = (), strict: bool = False) -> RuleSet:
    """Набор со всеми зарегистрированными правилами (стартовые + ваши, если модуль с ними импортирован)."""
    from book_meta.rules import latex, regions  # noqa: F401, PLC0415 - регистрация при импорте

    return REGISTRY.derive(disabled, strict)
