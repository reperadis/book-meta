# book-meta — стратегия тестирования и качества

**Статус:** обязательные правила для развития MVP
**Связанные документы:** [`specification.md`](specification.md), [`architecture.md`](architecture.md), [`formulas.md`](formulas.md)

## 1. Принципы

1. Доменная логика и adapters тестируются без скачивания реальных ML-весов.
2. Наличие tracer bullet не заменяет проверку требований на репрезентативном корпусе.
3. Тесты не должны закреплять известно неправильный контракт только потому, что он уже реализован.
4. Проверяются не только успешные объекты, но и issues, частичные результаты и отсутствие silent data loss.
5. Online и GPU никогда не требуются для обязательного CI.
6. Golden quality metrics отделены от быстрых pass/fail unit tests.

## 2. Базовые команды

```bash
# Установка проекта и dev dependencies
uv sync --extra dev

# Все быстрые тесты
uv run pytest -q

# Конкретный набор
uv run pytest tests/unit -q
uv run pytest tests/test_tracer_bullet.py -q

# С реальным Paddle, если он нужен для локальной интеграционной проверки
uv sync --extra dev --extra paddle
```

GPU-сборка Paddle и совместимость CUDA проверяются отдельно под целевую машину; обязательный CI не должен зависеть от GPU.

После добавления инструментов качества команды должны быть закреплены в CI и README:

```bash
uv run ruff check .
uv run mypy src
uv run import-linter
```

До появления соответствующих dependencies/configs эти команды являются целевыми, а не утверждением о текущей готовности.

## 3. Уровни тестов

### 3.1. Unit

Проверяют чистые функции, Pydantic models, rules и resolver:

- Rect/Location/zone validation;
- MathML validation;
- ISBN/УДК/ББК normalization;
- author parsing;
- LaTeX transforms/checks;
- caption/number association;
- MetadataResolver policy;
- BibLaTeX escaping/mapping;
- JSON round-trip.

### 3.2. Adapter contract tests

Одинаковые тесты для всех реализаций capability:

```text
BookReader
PageSource
AssetSource
LayoutAdapter
FormulaRecognizer
MetadataProvider
ArtifactStore
Exporter
```

Пример: каждый `PageSource` должен использовать одинаковые page indexing и Rect convention; каждый Exporter должен быть детерминированным и возвращать фактически записанные пути.

### 3.3. Integration с fake adapters

Используются настоящие внутренние adapters и подменённые внешние модели:

- текущий `fake_paddle` для Paddle classes;
- fake renderer с известными размерами;
- fake OCR с заранее заданным текстом;
- fake online provider;
- fake browser pagination с известными DOM rects.

Это основной способ проверить pipeline без тяжёлых dependencies.

### 3.4. Минимальные реальные fixtures

Нужны маленькие файлы:

- born-digital PDF;
- scanned PDF;
- PDF с Info/XMP/bookmarks/page labels;
- EPUB OPF/nav/NCX/spine;
- EPUB с native MathML + TeX annotation;
- fixed-layout/page-list EPUB;
- reflowable EPUB для pagination;
- DjVu с hidden text/outline и scan-only DjVu — для полной версии.

Fixtures должны быть минимальными и воспроизводимыми. Нельзя полагаться только на генерируемый одностраничный PDF с одной формулой.

### 3.5. Slow/E2E

Отдельные markers/profiles:

- реальные Paddle weights;
- CPU и доступный GPU;
- Playwright/Chromium pagination;
- DjVuLibre CLI;
- большие книги и память;
- optional live online smoke tests.

Они обязательны перед релизом соответствующей возможности, но не на каждый быстрый локальный запуск и не в базовом CI без dependencies.

## 4. Обязательные сценарии по требованиям

### 4.1. Pipeline/CLI

- smoke test `run()` и CLI;
- unsupported/corrupted input;
- magic bytes при неверном расширении;
- несоответствие явно переданного format содержимому;
- invalid/empty page selection;
- выбранные exporters и output paths;
- повторный запуск и закрытие resources;
- отключённые layout/OCR/network для native-only EPUB;
- частичный успех при ошибке одной страницы.

### 4.2. Formula cascade

См. [`formulas.md`](formulas.md#11-обязательные-тесты). Дополнительно:

- проверка приоритета веток по spy/fake calls;
- fallback именно после невалидного результата, а не только после `None`;
- ошибка MathML не останавливает соседние формулы;
- recognizer не может вернуть меньше результатов без issue;
- dropped/unmatched/filtered formulas попадают в stats/issues;
- compact JSON projection не удаляет полный доменный BookDocument.

### 4.3. EPUB pagination

- fixed-layout/page-list не используют synthetic page без необходимости;
- одинаковый EPUB + одинаковый profile даёт одинаковые Locations;
- другой profile явно создаёт другую projection;
- DOM/MathML element сохраняет исходный CFI;
- `top/middle/bottom` вычисляется по rect;
- элемент на границе трети страницы;
- элемент, пересекающий страницу/spread, получает документированную политику;
- pagination failure возвращает flow + issue без выдуманной страницы;
- source EPUB не изменяется;
- browser screenshot не используется для native MathML recognition.

### 4.4. Metadata и online

- container-only candidate;
- title page vs wrong PDF Info;
- imprint vs copyright year;
- конфликт мест/издателей;
- несколько авторов и сохранение порядка;
- невалидный ISBN checksum;
- УДК/ББК с русскими буквами и знаками;
- online не вызывается при уверенном внутреннем значении;
- online вызывается только для missing/uncertain разрешённых полей;
- online не перезаписывает confident internal silently;
- неверное издание при title search → review;
- timeout/HTTP error/cache/offline;
- credentials не попадают в Provenance/logs.

### 4.5. Figures/tables/schemes/covers

- raster/vector/mixed figure;
- caption и number по соседним блокам;
- «Схема …» → `semantic_kind=scheme`;
- неуверенная схема не получает уверенную классификацию;
- table region/preview без ложного утверждения о cells;
- OPF cover-image;
- PDF front cover;
- Zip Slip/asset path traversal rejected;
- относительные asset paths после переноса output directory.

### 4.6. Exports

- Unicode и специальные символы BibLaTeX;
- несколько авторов с корректным `and`;
- УДК/ББК custom fields;
- стабильный cite key;
- BibLaTeX parse round-trip;
- JSON Schema validation;
- Pydantic JSON round-trip;
- отсутствие `NaN`/`Infinity` в стандартном JSON;
- determinism при повторном export;
- review ссылается на существующие crops;
- ошибка записи не оставляет ложный успешный manifest.

## 5. Failure injection

Для каждого extractor желательно проверить:

1. `None`/empty result;
2. malformed result;
3. exception;
4. timeout;
5. часть результатов вместо полного списка;
6. невалидный Location;
7. невозможность записать asset.

Ожидаемый результат должен быть явным: fallback, issue, partial document или ошибка всего прогона. Нельзя использовать широкий `except Exception` для молчаливого продолжения без issue.

## 6. Golden corpus и метрики

### 6.1. Состав

После базового MVP формируется корпус с ручной разметкой:

```text
tests/golden/ или отдельное хранилище
├── manifest
├── books
├── bibliography expected values
├── element Locations/kinds/numbers
└── formula normalized MathML/LaTeX references
```

Корпус должен включать:

- разные издательства и годы;
- текстовые и сканированные PDF;
- разное качество сканов;
- многоавторские книги;
- УДК/ББК в разных оформлениях;
- formulas/figures/tables/schemes;
- EPUB native и reflowable;
- сложные и простые страницы.

### 6.2. Метрики

- bibliography field accuracy по каждому полю отдельно;
- author exact/normalized match и порядок;
- ISBN validity/exact match;
- element detection precision/recall;
- semantic kind accuracy;
- page/zone accuracy;
- caption/number accuracy;
- formula detection recall;
- MathML validity rate;
- formula normalized/exact match;
- processing time, peak memory, GPU memory;
- количество issues по типам.

Начальные пороги устанавливаются после baseline. Нельзя выбирать пороги так, чтобы скрыть регрессию. Изменения resolver/model/rules сравниваются с предыдущим baseline на одном корпусе и конфигурации.

## 7. Тесты, пересмотренные в P1

- Четырёхполевой JSON проверяется только как явная `SimpleFormulaProjection`, а полная доменная
  `Formula` — отдельными contract tests (MathML, Location, Provenance, issues, assets).
- EPUB/DjVu больше не закрепляются как постоянные stubs: проверяются capabilities и lifecycle
  источников; реализация относится к P3/P5.
- Self-fulfilling xfail и strict xfail на будущие metadata удалены; `tests/test_ingest.py`
  заполнен тестами формата/`SourceInfo`.
- Добавлены тесты schema 2.0, cascade issues/crop refs, одного renderer на прогон и
  направлений зависимостей между слоями.

## 8. CI

Минимальный обязательный CI после ближайшей стабилизации:

1. checkout и Python 3.11+;
2. установка проекта и dev dependencies;
3. unit/contract/integration tests с fake models;
4. CLI smoke test;
5. JSON Schema/BibLaTeX golden tests после их появления;
6. ruff/mypy/import-linter после введения конфигурации.

`.github/workflows/ci.yml` выполняет `uv sync --extra dev --frozen`, `uv run pytest -q` и CLI smoke test (`book-meta --help`, `python -m book_meta --help` и проверку кода 2 на отсутствующем файле) без ML-весов и сети.

## 9. Definition of Done для изменения

Изменение считается завершённым, когда:

- требование/ADR/схема не противоречат коду;
- добавлены успешный и failure tests;
- не потеряны Location/Provenance/issues/assets;
- быстрые тесты проходят без реальных моделей и сети;
- обновлены соответствующие docs и backlog;
- фактические ограничения явно перечислены;
- не появилось новых обратных зависимостей между слоями.
