# book-meta

Python-проект для извлечения из книг библиографических сведений, формул MathML, иллюстраций, таблиц, схем и обложек с привязкой к страницам.

Целевой результат — BibLaTeX (`.bib`) для библиографической записи, полный JSON для всех данных, assets и отчёт review.

## Текущий статус

Проект находится на стадии **PDF formula tracer bullet**, а не готового MVP.

| Возможность | Фактическое состояние |
|---|---|
| PDF | Частично: layout, текстовый слой, render, lifecycle source/renderer, formula crops |
| Формулы | Частично: model LaTeX → валидный MathML для PDF, полная доменная `Formula` с Location/Provenance/issues/assets; дешёвые native/text ветки не завершены |
| BookIR / BookDocument | Schema 2.0: Location/PageAnchor/FlowAnchor, Provenance, ExtractionIssue, Table/Cover, typed candidates, ArtifactStore |
| JSON | Полный `book.json` schema 2.0, debug `ir.json`, `assets/formulas/` |
| EPUB | Заглушка; capabilities/lifecycle объявлены, DOM track в P3 |
| DjVu | Заглушка; capabilities/lifecycle объявлены, Paged track в P5 |
| Библиография | Типизированные модели/candidates есть; извлечение пока не реализовано |
| BibLaTeX | Заглушка |
| Иллюстрации/таблицы/схемы/обложки | Модели и контракты есть; extractors не завершены |
| Review | Заглушка; issues и crop refs уже сохраняются в результате |

Сквозной pipeline находится в стадии стабилизации. Актуальные блокеры и порядок работ указаны в [`todos.md`](todos.md); перед использованием запускайте тесты и проверяйте код, а не только целевые диаграммы.

## Установка и проверка

Требуется Python 3.11+ и [`uv`](https://docs.astral.sh/uv/).

```bash
uv sync --extra dev
uv run pytest -q
```

CI выполняет `uv sync --extra dev --frozen`, быстрый suite с fake models и CLI smoke test без скачивания ML-весов.

Paddle не требуется для unit-тестов с fake models. Для локального CPU-запуска модельного пути:

```bash
uv sync --extra dev --extra paddle
```

GPU-сборка и совместимость CUDA настраиваются отдельно под конкретную машину. Наличие GPU не является обязательным для архитектуры проекта.

## CLI текущего tracer

Текущий CLI (для модельного пути нужны Paddle dependencies; unit-тесты работают с fake models):

```bash
uv run book-meta path/to/book.pdf -o out/book --pages 1-10
```

Текущие exporters пишут `book.json` (schema 2.0), debug `ir.json` и `assets/formulas/` в указанный каталог. Целевой комплект MVP описан в [`docs/specification.md`](docs/specification.md#5-выходные-данные) и будет включать также `book.bib` и `review.md`.

## Документация

| Документ | Назначение |
|---|---|
| [`docs/specification.md`](docs/specification.md) | Нормативное ТЗ, границы MVP, требования и критерии приёмки |
| [`docs/architecture.md`](docs/architecture.md) | Целевой Paged/DOM flow, компоненты, инварианты и миграция |
| [`docs/domain-model.md`](docs/domain-model.md) | BookIR/BookDocument, кандидаты, Location, MathML и exports |
| [`docs/migration-2.0.md`](docs/migration-2.0.md) | Migration note перехода доменной схемы 1.0 → 2.0 |
| [`docs/formulas.md`](docs/formulas.md) | Каскад формул, MathML contract, review и tests |
| [`docs/testing.md`](docs/testing.md) | Тестовая стратегия, fixtures, golden corpus и CI |
| [`docs/adr/`](docs/adr/) | Архитектурные решения и рассмотренные альтернативы |
| [`todos.md`](todos.md) | Актуальный backlog и прежние рабочие заметки |

ТЗ описывает требования, architecture/ADR — целевое решение, а этот README — краткий фактический статус. Старые drawio и `docs/diagrams/code-map.md` являются историческими snapshots.

## Для разработчиков и coding-агентов

Обязательные правила работы, команды, карта модулей и Definition of Done находятся в [`AGENTS.md`](AGENTS.md).

Ключевые инварианты:

- evidence, candidates и итоговый `BookDocument` не смешиваются;
- EPUB не проходит обязательный PDF/OCR-путь;
- каждая успешная формула содержит валидный MathML;
- Location, bbox, Provenance и issues не теряются ради компактного export;
- ошибка одного элемента не останавливает всю книгу;
- online обогащает только missing/uncertain поля, ожидаемые в книге;
- тяжёлые модели и сеть не нужны для обязательного быстрого test suite.
