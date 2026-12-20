"""Каркас эвристик: правила регистрируются декоратором и применяются по порядку.

Три вида правил:
  * region_rule  - получает список регионов страницы, возвращает (отфильтрованный/изменённый) список;
  * latex_rule   - получает LaTeX от модели, возвращает исправленный LaTeX;
  * latex_check  - ничего не меняет, возвращает текст проблемы или None. Проблемы снижают confidence.

Каждое сработавшее правило оставляет `RuleHit` (что и где изменилось) - по ним видно, какое правило
что испортило. Ошибка внутри правила не роняет прогон по книге (кроме `strict=True`, он нужен тестам).

Добавить правило:

    from book_meta.heuristics import latex_rule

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

from book_meta.ir import Region

log = logging.getLogger(__name__)


class Kind(StrEnum):
    """Вид правила: трансформация регионов, трансформация LaTeX или проверка без изменений."""
    REGIONS = "regions"
    LATEX = "latex"
    CHECK = "check"


@dataclass
class PageContext:
    """Контекст страницы для `region_rule`: все регионы до фильтрации и их индекс."""
    page_index: int
    regions: list[Region]            # все регионы страницы до применения правил


@dataclass
class LatexContext:
    """Контекст одного LaTeX-кропа: размеры и исходный регион для правил, зависящих от геометрии."""
    width_px: int | None = None      # размер кропа
    height_px: int | None = None
    region: Region | None = None
    formula_number: str | None = None
    formula_number_raw: str | None = None


@dataclass(frozen=True)
class RuleHit:
    """След сработавшего правила: имя, вид, что изменилось и какие регионы убраны.

    Нужен для отладки («какое правило что испортило») и для отчёта о ревью.
    """
    rule: str
    kind: Kind
    detail: str = ""
    removed: tuple[Region, ...] = field(default=(), compare=False)
    error: bool = False


RegionRule = Callable[[list[Region], PageContext], list[Region]]
LatexRule = Callable[[str, LatexContext], str]
LatexCheck = Callable[[str, LatexContext], "str | None"]


@dataclass(frozen=True)
class _Entry:
    """Запись реестра: имя, вид, порядок применения и сама функция правила."""
    name: str
    kind: Kind
    order: int
    fn: Callable


def _short(s: str, n: int = 80) -> str:
    """Сократить строку для `RuleHit.detail`, чтобы отчёт не разрастался."""
    return s if len(s) <= n else s[: n - 1] + "…"


class RuleSet:
    """Упорядоченный набор правил: регистрация, отключение части и применение по `order`.

    Создаётся через `default_rules()`; глобальный `REGISTRY` хранит всё, что зарегистрировано
    декораторами. Ошибка правила не роняет прогон, кроме `strict=True` (для тестов).
    """
    def __init__(self, entries: Iterable[_Entry] = (), disabled: Iterable[str] = (), strict: bool = False):
        """`disabled` — имена выключенных правил, `strict` — пробрасывать ошибки правил (тесты)."""
        self._entries: dict[str, _Entry] = {e.name: e for e in entries}
        self.disabled = set(disabled)
        self.strict = strict

    # регистрация
    def add(self, name: str, kind: Kind, fn: Callable, order: int = 100) -> None:
        """Зарегистрировать правило; одноимённое правило заменяется, `order` задаёт очерёдность."""
        self._entries[name] = _Entry(name, kind, order, fn)

    def derive(self, disabled: Iterable[str] = (), strict: bool = False) -> "RuleSet":
        """Новый набор с тем же составом, но другим `disabled`/`strict` (так работает `default_rules`)."""
        return RuleSet(self._entries.values(), disabled, strict)

    def names(self, kind: Kind | None = None) -> list[str]:
        """Имена правил: все зарегистрированные или только активные выбранного вида."""
        return [e.name for e in self._active(kind)] if kind else [e.name for e in self._entries.values()]

    def _active(self, kind: Kind | None) -> list[_Entry]:
        """Активные (не отключённые) правила выбранного вида, отсортированные по `order`."""
        es = [e for e in self._entries.values() if e.name not in self.disabled and (kind is None or e.kind == kind)]
        return sorted(es, key=lambda e: e.order)

    def _call(self, e: _Entry, *args):
        """Вызвать правило, поймав ошибку: одно сломанное правило не должно ронять прогон книги."""
        try:
            return e.fn(*args), None
        except Exception as exc:  # noqa: BLE001 - правила пишутся быстро, прогон книги не должен падать
            if self.strict:
                raise
            log.exception("rule %s failed", e.name)
            return None, f"ошибка правила: {exc!r}"

    # применение
    def apply_regions(self, regions: list[Region], ctx: PageContext) -> tuple[list[Region], list[RuleHit]]:
        """Применить все активные `region_rule` по порядку; вернуть итоговые регионы и `RuleHit`-и."""
        hits: list[RuleHit] = []
        cur = list(regions)
        for e in self._active(Kind.REGIONS):
            new, err = self._call(e, list(cur), ctx)
            if err:
                hits.append(RuleHit(e.name, Kind.REGIONS, err, error=True))
                continue
            removed = tuple(r for r in cur if r not in new)
            added = [r for r in new if r not in cur]
            if removed or added:
                hits.append(RuleHit(e.name, Kind.REGIONS, f"убрано {len(removed)}, добавлено/изменено {len(added)}", removed))
            cur = new
        return cur, hits

    def apply_latex(self, latex: str, ctx: LatexContext) -> tuple[str, list[RuleHit]]:
        """Применить все активные `latex_rule` по порядку; вернуть исправленный LaTeX и `RuleHit`-и."""
        hits: list[RuleHit] = []
        cur = latex
        for e in self._active(Kind.LATEX):
            new, err = self._call(e, cur, ctx)
            if err:
                hits.append(RuleHit(e.name, Kind.LATEX, err, error=True))
                continue
            if new != cur:
                hits.append(RuleHit(e.name, Kind.LATEX, f"{_short(cur)!r} -> {_short(new)!r}"))
                cur = new
        return cur, hits

    def check_latex(self, latex: str, ctx: LatexContext) -> list[str]:
        """Прогнать все проверки LaTeX; вернуть список проблем (пустой список — всё в порядке)."""
        issues: list[str] = []
        for e in self._active(Kind.CHECK):
            msg, err = self._call(e, latex, ctx)
            if err:
                issues.append(f"{e.name}: {err}")
            elif msg:
                issues.append(f"{e.name}: {msg}")
        return issues


# Глобальный реестр: декораторы ниже кладут сюда все правила, импортированные в процесс.
REGISTRY = RuleSet()


def region_rule(name: str, *, order: int = 100):
    """Декоратор: зарегистрировать правило над регионами страницы (фильтрация/изменение до распознавания)."""
    def deco(fn: RegionRule) -> RegionRule:
        """Зарегистрировать правило в глобальном `REGISTRY` и вернуть его без изменений."""
        REGISTRY.add(name, Kind.REGIONS, fn, order)
        return fn
    return deco


def latex_rule(name: str, *, order: int = 100):
    """Декоратор: зарегистрировать правило, исправляющее LaTeX после модели."""
    def deco(fn: LatexRule) -> LatexRule:
        """Зарегистрировать правило в глобальном `REGISTRY` и вернуть его без изменений."""
        REGISTRY.add(name, Kind.LATEX, fn, order)
        return fn
    return deco


def latex_check(name: str, *, order: int = 100):
    """Декоратор: зарегистрировать проверку LaTeX; проблема снижает confidence и ведёт на ревью."""
    def deco(fn: LatexCheck) -> LatexCheck:
        """Зарегистрировать проверку в глобальном `REGISTRY` и вернуть её без изменений."""
        REGISTRY.add(name, Kind.CHECK, fn, order)
        return fn
    return deco


def default_rules(disabled: Iterable[str] = (), strict: bool = False) -> RuleSet:
    """Набор со всеми зарегистрированными правилами (стартовые + ваши, если модуль с ними импортирован)."""
    from book_meta.rules import latex, regions  # noqa: F401, PLC0415 - регистрация при импорте

    return REGISTRY.derive(disabled, strict)
