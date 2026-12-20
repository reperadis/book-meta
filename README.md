# book-meta

Python-проект для извлечения из книг библиографических сведений, формул MathML, иллюстраций, таблиц, схем и обложек с привязкой к страницам.

Целевой результат — BibLaTeX (`.bib`) для библиографической записи, полный JSON для всех данных, assets и отчёт review.

## Текущий статус

Проект находится на стадии **PDF formula tracer bullet**, а не готового MVP.

| Возможность | Фактическое состояние |
|---|---|
| PDF | Частично: layout, текстовый слой, render, formula image path |
| Формулы | Частично: model LaTeX → MathML для PDF; дешёвые native/text ветки не завершены |
| BookIR / BookDocument | Базовые модели и сквозная заготовка |
| JSON | `book.json` и debug `ir.json` |
| EPUB | Заглушка; DOM track проектируется |
| DjVu | Заглушка; полная версия будет использовать Paged track |
| Библиография | Модель есть, извлечение пока не реализовано |
| BibLaTeX | Заглушка |
| Иллюстрации/таблицы/схемы/обложки | Часть evidence и моделей есть; extractors не завершены |
| Review | Заглушка |

Сквозной pipeline находится в стадии стабилизации. Актуальные блокеры и порядок работ указаны в [`todos.md`](todos.md); перед использованием запускайте тесты и проверяйте код, а не только целевые диаграммы.

## Установка и проверка

Требуется Python 3.11+ и [`uv`](https://docs.astral.sh/uv/).

```bash
uv sync --extra dev
uv run pytest -q
```

Paddle не требуется для unit-тестов с fake models. Для локального CPU-запуска модельного пути:

```bash
uv sync --extra dev --extra paddle
```

GPU-сборка и совместимость CUDA настраиваются отдельно под конкретную машину. Наличие GPU не является обязательным для архитектуры проекта.

## CLI текущего tracer

После стабилизации P0 и установки необходимых model dependencies:

```bash
uv run book-meta path/to/book.pdf -o out/book --pages 1-10
```

Текущие JSON exporters пишут `book.json` и `ir.json` в указанный каталог. Целевой комплект MVP описан в [`docs/specification.md`](docs/specification.md#5-выходные-данные) и будет включать `book.bib`, полный `book.json`, `assets/` и `review.md`.

## Документация

| Документ | Назначение |
|---|---|
| [`docs/specification.md`](docs/specification.md) | Нормативное ТЗ, границы MVP, требования и критерии приёмки |
| [`docs/architecture.md`](docs/architecture.md) | Целевой Paged/DOM flow, компоненты, инварианты и миграция |
| [`docs/domain-model.md`](docs/domain-model.md) | BookIR/BookDocument, кандидаты, Location, MathML и exports |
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
