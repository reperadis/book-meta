# book-meta

Превращаем книги PDF/EPUB/DjVu в структурированный `BookDocument`: оглавление, библиографические данные, формулы, рисунки и ссылки.

## Что уже работает

Сейчас в репозитории есть сквозной сценарий («tracer bullet») для **PDF**:

```text
PDF -> BookIR (блоки, регионы layout, текстовый слой, метаданные)
    -> формулы (PaddleLayout + PP-FormulaNet)
    -> BookDocument
    -> out/book.json + out/ir.json
```

- **PDF**: `read_ir()` сохраняет регионы layout-модели и текст внутри них в `BookIR`; каскад формул применяет эвристики и распознаёт вырезанные фрагменты моделью PaddleOCR.
- **EPUB** и **DjVu**: заготовки `EpubSource` и `DjvuSource`, реализация — в `todos.md`.
- **Дешёвые ветки каскада формул** (TeX-аннотация, MathML, текстовый слой PDF) пока заглушки и возвращают `None`.

Подробнее о границах стадий и текущем состоянии — в [`docs/architecture.md`](docs/architecture.md).

## Установка

Нужен Python 3.11+.

```bash
pip install -e .
# или с зависимостями для моделей PaddleOCR (CPU):
pip install -e ".[paddle]"
# для тестов:
pip install -e ".[dev]"
```

Основные зависимости: `pydantic`, `pillow`, `pymupdf`. Для распознавания формул дополнительно нужен `paddleocr` с `paddlepaddle`; импорт ленивый, без него работает `ir.json` и тесты с заглушками.

## Запуск

```bash
book-meta book.pdf -o out/
book-meta book.pdf -o out/ --pages 5-9 -v
book-meta book.pdf -o out/ --include-inline --threads 4
```

Полезные флаги:

| Флаг | Назначение |
|---|---|
| `-o, --out` | каталог для артефактов (по умолчанию `out/`) |
| `--pages` | страницы с единицы: `3`, `5-9`, `1,4,7-8` |
| `--include-inline` | не отбрасывать inline-формулы правилом `drop_inline_formulas` |
| `--layout-model`, `--formula-model` | переопределить модели PP-DocLayout / PP-FormulaNet |
| `--device`, `--threads` | настройки PaddleOCR (по умолчанию CPU) |
| `-v, --verbose` | логи прогресса чтения и распознавания |

Результат:

- `out/book.json` — итоговый `BookDocument`: `source`, `bibliography`, `formulas`, `toc`, `stats`, `warnings` и др.;
- `out/ir.json` — отладочное представление `BookIR`: блоки, их текст, регионы и метаданные контейнера;
- кропы формул и `review.md` пока не экспортируются (см. `todos.md`).

Для отладки модельной части без сборки полного `BookDocument` есть [`scripts/model_demo.py`](scripts/model_demo.py):

```bash
python scripts/model_demo.py book.pdf --pages 10-20 -o model_demo.json --debug-dir debug
```

## Структура репозитория

```text
src/book_meta/
  ir.py                 BookIR, Block, TocNode
  ingest.py             определение формата и source_info
  readers/              BookSource: PDF, EPUB (заглушка), DjVu (заглушка), layout-адаптеры
  extractors/           извлечение данных: формулы, каскад, распознаватели, layout из IR
  rules/                эвристики над регионами и LaTeX
  models/               доменные модели: BookDocument, Formula, BibRecord, Location, Provenance
  assemble.py           BookIR + Extracted -> BookDocument
  exporters/            json (book/ir), bibtex и review (заглушки)
  pipeline.py           open -> read -> extract -> assemble
  cli.py                командная строка `book-meta`
docs/                   архитектура, формулы, заметки, исторические drawio-диаграммы
tests/                  сквозной тест tracer bullet и unit-тесты эвристик/адаптеров
todos.md                список следующих задач
```

## Документация

- [`docs/architecture.md`](docs/architecture.md) — стадии, инварианты, форматы, интерфейсы, текущее состояние.
- [`docs/formulas.md`](docs/formulas.md) — поток данных и каскад формул, правила, зависимости модулей.
- [`docs/book-notes.md`](docs/book-notes.md) — идеи из книги по структурному распознаванию.
- [`docs/diagrams/README.md`](docs/diagrams/README.md) — про старые drawio-диаграммы.
- [`todos.md`](todos.md) — что делать дальше.

## Тесты

```bash
pytest
```

Сквозной тест `tests/test_tracer_bullet.py` подменяет `paddleocr` заглушкой, поэтому не требует весов моделей.
