# book-meta — архитектура

**Статус:** целевая архитектура и план эволюции текущего кода
**Нормативные требования:** [`specification.md`](specification.md)
**Архитектурные решения:** [`adr/0001-dual-track-pipeline.md`](adr/0001-dual-track-pipeline.md), [`adr/0002-epub-pagination.md`](adr/0002-epub-pagination.md)

> Этот документ не утверждает, что все описанные компоненты уже реализованы. Фактический статус приведён в разделе 2 и в корневом `README.md`. Перед изменением API сверяйтесь с кодом и тестами.

## 1. Архитектурные драйверы

1. PDF/DjVu и EPUB имеют разную природу: страницы и пиксели против DOM и native semantics.
2. Основной корпус — русские сканы; OCR/layout неизбежны, но должны запускаться только там, где нужны.
3. Формула считается успешно извлечённой только с валидным MathML.
4. Результат распознавания вероятностен: Location, Provenance, кандидаты и review являются частью продукта, а не отладочным мусором.
5. GPU может быть слабым или отсутствовать; тяжёлые зависимости заменяемы.
6. Книги длинные: повторный layout/render/OCR и неограниченные batches нежелательны.
7. BibLaTeX хранит библиографическую запись, но не полный граф элементов; полный результат сохраняется в JSON/assets.
8. Новые форматы, поля, extractors и exporters не должны требовать переписывания pipeline.

## 2. Текущее и целевое состояние

### 2.1. Фактический tracer bullet

На момент написания документа основной реализованный путь:

```text
PDF → PaddleLayout → BookIR → image formula model → LaTeX checks
    → MathML → BookDocument → book.json + ir.json
```

Реализованы полезные порты `BookSource`, `LayoutAdapter`, `FormulaRecognizer`, `PageRenderer`, модели Location/Provenance, RuleSet и `FormulaCandidate`.

После P1 (schema 2.0) реализованы полные доменные `Formula`/`Location`/`Provenance`/
`ExtractionIssue`, `Table`/`Cover`-модели, typed candidates, `ArtifactStore` для crops,
capabilities и lifecycle source/renderer, один renderer на прогон и единый слой
`Region`/`TocNode` без обратных зависимостей.

Ограничения текущего кода:

- EPUB и DjVu readers — заглушки (capabilities и lifecycle уже объявлены);
- BibTeX/BibLaTeX и review exporters — заглушки;
- библиографическая запись пока создаётся пустой, metadata extractors не реализованы;
- extractors для `Figure`/`Table`/`Cover` и caption/number association не реализованы;
- дешёвые ветки каскада формул (native MathML/TeX annotation/PDF text) пока не активны: по решению для P0/P1 используется только model path;
- расширенная MathML validation/security (allowlist, внешние ссылки, foreign content) отложена по решению и не считается выполненной.

CI устанавливает проект по отслеживаемому `uv.lock`, запускает быстрый suite и CLI smoke test. Эти ограничения являются backlog, а не целевыми инвариантами.

### 2.2. Целевая форма

Модульный монолит:

- **Ports and Adapters** для внешних библиотек, моделей, утилит и online providers;
- **Paged track** для PDF/DjVu и других страничных источников;
- **DOM track** для EPUB;
- **Fork/Join** на уровне кандидатов;
- **Blackboard + MetadataResolver** для библиографии;
- **Chain of Responsibility** для MathML;
- **Registry/Strategy** для расширений;
- при необходимости позже — **Workflow/Checkpoints** поверх тех же стадий.

## 3. Сквозной flow

```mermaid
flowchart TD
    FILE["BookFile<br/>magic bytes + hash"] --> CAP["Source capabilities"]
    CAP --> PAGED["Paged source<br/>PDF / DjVu"]
    CAP --> DOM["DOM source<br/>EPUB"]

    PAGED --> PR["Container metadata<br/>text / outline / render"]
    PR --> PL["Layout detection<br/>regions + blocks"]
    PL --> IR["Common BookIR"]

    DOM --> DR["OPF / spine / DOM<br/>MathML / assets / CFI"]
    DR --> PAG["Page-list или<br/>synthetic pagination"]
    PAG --> IR

    IR --> FORK{"Extractor registry"}
    FORK --> META["Metadata extractors"]
    FORK --> ELEM["Element extractors"]

    META --> FC["FieldCandidate[]"]
    ELEM --> EC["ElementCandidate[]<br/>issues + artifacts"]

    FC --> JOIN["Validation / normalization<br/>conflict resolution"]
    EC --> JOIN
    JOIN --> NET{"Нужны поля<br/>из книги?"}
    NET -->|"да, только missing/uncertain"| ONLINE["Online provider candidates"]
    NET -->|"нет"| RESOLVE
    ONLINE --> RESOLVE["MetadataResolver + Assembler"]
    RESOLVE --> DOC["BookDocument"]
    DOC --> BIB["BibLaTeX"]
    DOC --> JSON["Full JSON"]
    DOC --> REVIEW["Review + assets"]
```

Paged и DOM tracks не обязаны выполняться одновременно для каждой книги. Выбор стадий зависит от capabilities и evidence, а не от набора `if format == ...`, разбросанного по extractors.

## 4. Инварианты

### 4.1. Evidence, candidate, result — три разных состояния

- **BookIR** содержит то, что прочитано из источника.
- **Candidate** содержит предположение extractor-а и ссылку на evidence.
- **BookDocument** содержит выбранный и проверенный результат.

`Block` не должен превращаться в `Formula`/`Figure` и не должен содержать финальные доменные объекты. Итоговый элемент ссылается на исходный блок через `Location.block_idx`, если элемент порождён блоком.

### 4.2. Detection и recognition разделены

- Detection: «на странице есть формула/таблица/рисунок».
- Recognition: «эта формула имеет данный MathML», «эта подпись содержит номер 2.3».

Layout adapter не должен знать о BibLaTeX или MathML-конвертации. Formula recognizer не должен определять итоговую библиографическую запись.

### 4.3. Native evidence предпочтительнее модели

Для каждого элемента, а не для всего файла сразу:

```text
native MathML / explicit TeX / DOM semantics
    → текстовый слой и детерминированные правила
    → OCR / image model
    → review
```

Более дешёвый источник принимается только после валидации. Неверные container metadata не имеют безусловного приоритета над хорошо распознанным титульным листом.

### 4.4. Доменная модель не урезается ради exporter

Location, bbox, provenance, issues и diagnostics нельзя удалять из внутренней модели только потому, что конкретный JSON/BibLaTeX должен быть компактным.

Для компактного вывода создаётся **export projection/DTO**.

### 4.5. Частичный результат лучше падения всей книги

Ошибка элемента превращается в `ExtractionIssue` и по возможности не мешает остальным элементам. Ошибки конфигурации, повреждение всего контейнера и невозможность записи результата остаются ошибками прогона.

### 4.6. Нет неявного online

Online provider вызывается после оценки внутренних кандидатов и только для разрешённых ТЗ полей. При отключённой сети он не импортируется и не выполняется.

## 5. Source layer

### 5.1. Capabilities вместо одного перегруженного интерфейса

Целевые контракты концептуально выглядят так:

```python
class BookReader(Protocol):
    def read_ir(self) -> BookIR: ...

class PageSource(Protocol):
    def render_page(self, page_index: int, dpi: int) -> Image: ...
    def render(self, page_index: int, bbox: Rect, dpi: int) -> Image: ...

class AssetSource(Protocol):
    def asset(self, ref: str) -> bytes: ...
```

Один source может реализовывать несколько capabilities. EPUB без необходимости не реализует page renderer; fixed-layout или пагинированная EPUB-проекция может его предоставить.

Дополнительные capabilities могут описывать native text, outline, DOM, XMP и page-list. Extractor должен объявлять, какие capabilities ему необходимы.

### 5.2. PagedBackend и общий PDF/DjVu flow

PDF и DjVu следует объединять через composition:

```text
PagedBookReader
  └─ PagedBackend (Strategy)
       ├─ PyMuPDF backend
       └─ DjVuLibre backend
```

Backend отвечает за форматные операции: metadata, text, outline, page count, render, native assets. Общий reader создаёт блоки, Location и регионы. Наследование через большой Template Method не обязательно.

### 5.3. DOM track

EPUB reader:

1. проверяет ZIP/mimetype/container.xml;
2. читает OPF metadata, manifest и spine;
3. разбирает XHTML/SVG/MathML безопасным XML parser;
4. создаёт текстовые, math, image, vector и table blocks;
5. сохраняет CFI/DOM path/href/spine index;
6. предоставляет assets без небезопасной распаковки;
7. использует page-list/fixed-layout либо создаёт synthetic pagination profile.

Browser pagination связывается с исходными DOM-элементами по стабильным временным IDs; native MathML не распознаётся повторно по screenshot.

## 6. BookIR и ExtractionContext

BookIR хранит evidence и ссылки на evidence, но не обязан содержать все бинарные изображения в JSON.

Рекомендуемое содержимое:

- источник, формат и capabilities;
- container metadata;
- blocks и reading order;
- `Region` с нормализованным bbox;
- TOC/outline;
- page count/page labels;
- DOM/CFI или page anchors;
- refs на assets/renders, а не base64 всей книги.

Extractors получают контекст:

```python
@dataclass
class ExtractionContext:
    ir: BookIR
    pages: PageSource | None
    assets: AssetSource | None
    artifacts: ArtifactStore
    config: Config
    online: OnlineGateway | None
```

Конкретная структура может отличаться, но extractor не должен сам заново открывать исходный файл по `ir.source_path`, если нужная capability уже предоставлена source layer.

`IRLayout` можно сохранить на переходный период. В конечном виде допустимо передавать уже сохранённые `Region[]` напрямую, без повторного layout.

## 7. Extractors и кандидаты

### 7.1. Общий результат

Extractor возвращает не изменённый вручную `BookDocument`, а результат:

```text
ExtractionResult
├── field_candidates
├── element_candidates / domain elements
├── issues
├── artifact refs
└── stats
```

Это позволяет:

- запускать extractors независимо;
- тестировать resolver отдельно;
- повторять одну стадию;
- не терять неуспешные кандидаты;
- добавлять online provider как обычный metadata extractor.

### 7.2. Metadata track

Источники кандидатов:

1. PDF Info/XMP, EPUB OPF;
2. native title/imprint/colophon text;
3. OCR выбранных страниц и регионов;
4. детерминированные ISBN/УДК/ББК parsers;
5. online fallback по правилам ТЗ.

`MetadataResolver` учитывает:

- валидность и нормализацию;
- надёжность источника **для конкретного поля**;
- подтверждение несколькими evidence;
- расположение в книге;
- конфликт изданий;
- выбранное значение, альтернативные кандидаты и причину решения.

Нельзя реализовывать resolver как последовательность присваиваний, где последний источник молча побеждает.

### 7.3. Element track

Общие extractors работают с `LocatedElement`:

- FormulaExtractor;
- FigureExtractor (`illustration`, `scheme`, `chart`, `other`);
- TableExtractor;
- CoverExtractor.

Caption/number association должна быть общей там, где это возможно: один механизм ищет соседние caption/number blocks, а специфические правила только настраивают шаблоны «Рис.», «Таблица», «Схема», formula number.

Подробный formula flow: [`formulas.md`](formulas.md).

## 8. Assemble

Assembler:

- принимает разрешённые библиографические поля;
- принимает валидные доменные элементы;
- сохраняет кандидаты/resolution decisions, предусмотренные схемой;
- собирает structured issues и stats;
- связывает artifact refs;
- формирует стабильный `book_id`;
- создаёт `BookDocument`.

Assembler не выполняет OCR, layout, formula recognition и online requests.

## 9. Artifacts и exports

### 9.1. ArtifactStore

`ArtifactStore` отвечает за бинарные файлы:

```text
put(bytes, kind, suggested_name) → ArtifactRef
```

В `BookDocument` сохраняются относительные refs, размеры/MIME при необходимости, но не PNG bytes. Crop формулы не должен исчезать между `FormulaCandidate` и review exporter.

### 9.2. Exporter protocol

```python
class Exporter(Protocol):
    name: str

    def write(self, doc: BookDocument, out_dir: Path) -> list[Path]: ...
```

Реестр отделяет pipeline от CLI:

```text
biblatex → book.bib
json     → book.json + JSON Schema/round-trip checks
review   → review.md + assets
ir       → debug ir.json
```

BibLaTeX exporter отображает только библиографическую запись. JSON exporter сохраняет полный доменный документ. Review exporter использует issues и assets, не повторяя recognition.

## 10. Ошибки и наблюдаемость

Использовать структурированный `ExtractionIssue`:

```text
code, stage, severity, message,
object_id, Location, Provenance, details
```

Обязательные ситуации для issue/stats:

- invalid/empty model output;
- MathML conversion failure;
- recognizer output count mismatch;
- dropped/unmatched/filtered candidate;
- OCR/model unavailable;
- invalid ISBN candidate;
- conflicting metadata;
- online failure/cache hit;
- EPUB pagination unavailable;
- страница частично обработана.

Логи не заменяют issues. В stats записываются фактически использованные модели/версии, а не просто значения из Config.

## 11. Производительность и ресурсы

- Один composition root создаёт renderer/source и закрывает их через context manager/finally.
- Не создавать второй renderer в formula cascade.
- Layout выполняется один раз для выбранных страниц; его регионы кэшируются в BookIR/checkpoint.
- Для imprint OCR выбираются первые/последние и layout-перспективные страницы.
- Formula recognition использует bounded page-level batches; один batch на всю книгу не является обязательным и может быть вреден по памяти.
- GPU/CPU, model size, DPI и batch size настраиваются отдельно от доменной логики.
- EPUB native-only сценарий не загружает Paddle.
- Hash большого файла вычисляется потоково один раз на прогон.
- После базового MVP можно добавить content-addressed checkpoints: `(book_hash, stage_version, config_fingerprint)`.

## 12. Зависимости модулей

Целевые правила:

```text
models          → только стандартная библиотека/Pydantic и общие value objects
ir              → общие Location/Rect types, но не readers/extractors
readers         → ir + models + backend protocols
rules           → ir/common types, но не readers/extractors
extractors      → ir + models + rules + source protocols + utils
application     → readers + extractors + assemble + exporters
exporters       → models + artifact/export utils, но не readers/models ML
cli             → application + exporters
```

Конкретные исправления текущего кода:

- перенести `Region`/`RegionKind` из `readers` в нейтральный IR/common layer;
- убрать зависимость `rules/latex.py` от helper в `extractors`;
- не импортировать итоговой моделью `BookDocument` evidence `TocNode` из `ir.py`; выделить общий/domain TOC type;
- тяжёлые зависимости импортировать лениво внутри adapters.

`import-linter` следует использовать для закрепления правил после стабилизации пакетов.

## 13. Расширение системы

### Новый reader

1. Реализовать нужные source capabilities.
2. Преобразовать evidence в общий BookIR без потери native semantics.
3. Зарегистрировать backend в ReaderRegistry.
4. Добавить общие source contract tests и минимальный fixture.
5. Не изменять exporters и доменный resolver без необходимости.

### Новое библиографическое поле

1. Добавить требование и правила нормализации.
2. Добавить typed field или версионированный extension.
3. Создавать `FieldCandidate` в нужных extractors.
4. Описать resolver policy.
5. Добавить BibLaTeX/JSON mapping и golden tests.

### Новый элемент

1. Наследовать/использовать общий `LocatedElement` контракт.
2. Обеспечить id, Location, Provenance, issues и assets.
3. Добавить extractor в registry.
4. Обновить JSON Schema и exporters, не меняя source readers.

### Новый exporter

1. Реализовать Exporter protocol.
2. Зарегистрировать имя и CLI selection.
3. Проверить round-trip/escape/Unicode/determinism.
4. Не менять extractors.

## 14. Порядок миграции текущего кода

1. Восстановить стабильный pipeline и включить тесты в CI.
2. Зафиксировать целевые `BookDocument`, `Formula`, Location и issue contracts; compact formula JSON сделать projection.
3. Убрать обход `BookSource` и обратные зависимости модулей.
4. Реализовать `ExtractionResult`, structured issues и сохранение crops.
5. Сделать container metadata → candidates → resolver → BibLaTeX на тестовом PDF.
6. Реализовать EPUB DOM track и native MathML.
7. Добавить EPUB pagination и Location mapping.
8. Добавить figures/tables/schemes/covers на существующих регионах.
9. Реализовать DjVuBackend на DjVuLibre.
10. Добавить checkpoints и дополнительные model backends только после появления golden baseline.

Подробный backlog: корневой [`todos.md`](../todos.md).

## 15. Что не следует вводить

- Микросервисы, Celery/Kubernetes и распределённую БД для локального MVP.
- Единый универсальный `dict` вместо типизированного доменного ядра.
- Отдельные Formula/Location/Exporter модели для каждого расширения.
- Обязательную конвертацию EPUB в PDF.
- LLM/OCR как первый источник при наличии native evidence.
- Автоматическое «обогащение» книги произвольными сведениями из интернета.
- DI-фреймворк и class-for-every-function без практической необходимости.
