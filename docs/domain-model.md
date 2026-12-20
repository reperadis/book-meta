# book-meta — доменная модель и выходные контракты

**Статус:** целевая модель; Pydantic-схема 2.0 реализована для BookDocument/Formula/Location/issues/artifacts (см. [`migration-2.0.md`](migration-2.0.md)); extractors figures/tables/covers/bibliography ещё впереди
**Связанные документы:** [`specification.md`](specification.md), [`architecture.md`](architecture.md)

## 1. Принципы

1. Evidence, candidates и итоговые доменные объекты разделены.
2. Общие поля типизированы; неизвестные расширения изолированы в `extensions`, а не распределены по произвольным `dict` повсюду.
3. Location и Provenance являются частью доменного результата.
4. Export projection может быть компактнее доменной модели, но не определяет её.
5. Неизвестная confidence равна `None`, а не `NaN`; JSON должен оставаться стандартным и переносимым.
6. Все enums сериализуются стабильными строками.
7. Pydantic-модели являются источником генерируемой JSON Schema после реализации целевой схемы.

## 2. Иерархия данных

```text
BookFile / SourceInfo
        ↓ read
BookIR
  ├─ container metadata
  ├─ Block[]
  ├─ Region[]
  ├─ TOC
  └─ page/flow evidence
        ↓ extract
FieldCandidate[] + ElementCandidate[] + ExtractionIssue[] + ArtifactRef[]
        ↓ validate / resolve / assemble
BookDocument
  ├─ BibRecord
  ├─ Formula[]
  ├─ Figure[]       # illustration / scheme / chart / other
  ├─ Table[]
  ├─ Cover[]
  ├─ candidates / resolution decisions
  ├─ issues / stats
  └─ pagination profile, если использовался
```

## 3. Общие value objects

### 3.1. Rect

Нормализованный прямоугольник относительно страницы:

```text
x0, y0, x1, y1: float
0 ≤ x0 ≤ x1 ≤ 1
0 ≤ y0 ≤ y1 ≤ 1
```

Начало координат — левый верхний угол неповёрнутой page projection. Для страниц с rotation/cropbox adapter должен зафиксировать применённую координатную конвенцию и при необходимости page size/rotation.

Rect валидируется моделью, а не только конкретным Paddle adapter.

### 3.2. VerticalZone

```text
top | middle | bottom
```

Определяется по `bbox.cy`:

- `[0, 1/3)` → `top`;
- `[1/3, 2/3)` → `middle`;
- `[2/3, 1]` → `bottom`.

Если bbox недоступен, но DOM renderer возвращает client rect, используется тот же алгоритм. Зона не вычисляется по порядковому номеру блока на странице.

### 3.3. PageAnchor

Концептуальные поля:

| Поле | Тип | Назначение |
|---|---|---|
| `page_index` | `int ≥ 0` | Внутренний индекс физической или synthetic page projection. |
| `page_number` | `int ≥ 1` | Порядковый номер проекции; обычно `page_index + 1`. |
| `printed_label` | `str \| None` | Печатный номер/метка: `"xviii"`, `"17"`; не создаётся из догадки. |
| `kind` | enum | `physical`, `page_list`, `fixed_layout`, `synthetic`. |
| `bbox` | `Rect \| None` | Исходное точное положение для crop/review. |

`page_number` не должен молча называться печатным номером. Для synthetic EPUB значение верно только вместе с pagination profile.

### 3.4. FlowAnchor

| Поле | Тип | Назначение |
|---|---|---|
| `spine_index` | `int ≥ 0` | Позиция EPUB spine item. |
| `href` | `str` | Относительный идентификатор ресурса, не произвольный filesystem path. |
| `dom_path` | `str \| None` | XPath/CSS или иной стабильный путь. |
| `epub_cfi` | `str \| None` | Исходный EPUB CFI. |
| `char_offset` | `int \| None` | Текстовая позиция, если доступна. |

### 3.5. Location

```text
block_idx: int | None
order: int | None
chapter_path: list[str]
page: PageAnchor | None
flow: FlowAnchor | None
vertical_zone: top | middle | bottom | None
progress: float | None  # 0..1
```

Для принятого элемента MVP должен существовать page anchor, включая synthetic page, и вертикальная зона. Flow anchor сохраняется дополнительно для EPUB. При аварийном отсутствии pagination допускается только неполный candidate/review result с issue, а не мнимый успешный элемент.

`block_idx` обязателен, если элемент создан из BookIR block. `order` не используется как стабильный идентификатор между разными конфигурациями прогона.

### 3.6. PaginationProfile

Хранится один раз на пагинированную проекцию в `BookDocument`/manifest и содержит:

```text
profile_id
engine + engine_version
adapter_version
viewport_width / viewport_height
device_scale_factor
font_scale
layout_mode
css/settings fingerprint
```

`PageAnchor(kind="synthetic")` ссылается на этот профиль. Разные профили образуют разные проекции одного исходного EPUB.

## 4. Provenance и диагностика

### 4.1. Provenance

| Поле | Назначение |
|---|---|
| `extractor` | Стабильное имя: `bib.opf`, `formula.paddle`, `figure.caption`. |
| `method` | `container_meta`, `mathml_native`, `tex_annotation`, `pdf_text`, `ocr`, `image_model`, `heuristic`, `online`, `manual`. |
| `version` | Версия extractor/model/backend. |
| `confidence` | `float 0..1` или `None`; эвристическая оценка не называется модельной вероятностью. |
| `needs_review` | Явный флаг очереди review. |
| `evidence_location` | Ссылка на evidence, если применимо. |
| `provider` | Online provider или external tool, если применимо. |
| `source_query` | ISBN/query/request id без секретов и credentials. |
| `fetched_at` | Timestamp только для online/external изменяемых источников. |

В stats/provenance следует сохранять фактически использованную версию модели, а не только имя из конфигурации.

### 4.2. ExtractionIssue

```text
code: str
stage: str
severity: info | warning | error
message: str
object_id: str | None
location: Location | None
provenance: Provenance | None
details: dict[str, JSONValue]
```

Примеры стабильных кодов:

- `formula_empty_output`;
- `formula_mathml_invalid`;
- `recognizer_result_count_mismatch`;
- `metadata_conflicting_candidates`;
- `isbn_checksum_failed`;
- `online_provider_unavailable`;
- `epub_pagination_unavailable`;
- `asset_extraction_failed`.

В schema 2.0 также используются коды `formula_latex_check_failed`, `formula_number_invalid`, `formula_location_missing`, `formula_validation_failed`, `formula_recognition_unavailable`, `formula_candidate_unmatched`, `formula_crop_failed`, `formula_render_failed`, `formula_region_filtered`, `recognizer_failed` (см. [`migration-2.0.md`](migration-2.0.md)).

`BookDocument.warnings: list[str]` недостаточен для целевой схемы. Во время миграции строки могут генерироваться как compatibility projection из structured issues.

## 5. Кандидаты и resolver

### 5.1. FieldCandidate[T]

```text
value: T
provenance: Provenance
location: Location | None
raw_value: str | None
normalization_notes: list[str]
```

`value` не ограничивается строкой: это может быть список авторов, год, идентификатор или структурированное место издания.

Невалидный кандидат может быть сохранён для review, но resolver не должен принять его как подтверждённое значение.

### 5.2. ResolutionDecision

Для каждого разрешённого поля желательно хранить:

```text
field_path
selected_candidate_id | None
reason_code
alternatives_considered
needs_review
```

Примеры `reason_code`: `only_valid_candidate`, `title_page_priority`, `corroborated`, `isbn_provider_match`, `unresolved_conflict`, `no_candidate`.

Нельзя оставлять только итоговое значение и удалять все альтернативы, если между источниками был конфликт.

## 6. Библиографическая запись

### 6.1. Person

MVP:

```text
family: str | None
given: str | None
raw: str
```

Если разбор ФИО неуверенный, заполняется `raw`, а структурированные части не выдумываются. Порядок авторов в `BibRecord.authors` соответствует порядку в избранном evidence.

В полной версии добавляются роли и/или отдельные `Contributor` типы для editor/translator/compiler и corporate authors.

### 6.2. BookIdentifiers

```text
isbn: list[str]
udc: list[str]
bbk: list[str]
```

- ISBN нормализуется и проверяется контрольная сумма.
- УДК/ББК остаются строками и сохраняют значащие символы и русские буквы.
- DOI/ISSN/LCC/DDC и другие идентификаторы могут быть добавлены без изменения readers.

### 6.3. BibRecord

Поля MVP:

```text
cite_key: str
title: str | None
authors: list[Person]
publication_kind: str | None
year: int | None
publisher: str | None
locations: list[str]
identifiers: BookIdentifiers
candidates: dict[str, list[FieldCandidate]]
resolutions: dict[str, ResolutionDecision]
extensions: dict[str, JSONValue]
```

`publication_kind` содержит «учебник», «монография», «журнал» и т. п. и не смешивается с фактическим подзаголовком названия.

Год копирайта, год сканирования и год издания являются разными кандидатами. Для итогового `year` resolver должен выбрать год издания или оставить значение неразрешённым.

## 7. Общий элемент книги

Концептуальный `LocatedElement`:

```text
id: str
location: Location
number: str | None
number_raw: str | None
title: str | None
caption: str | None
assets: ElementAssets
provenance: Provenance
issues: list[ExtractionIssue]
```

ID должен быть стабильным в пределах прогона и по возможности между повторными прогонами с той же конфигурацией. Он не должен зависеть только от позиции в отфильтрованном списке: подходят book hash + evidence anchor + element kind.

## 8. Formula

```text
LocatedElement
mathml: str
latex: str | None
mathml_source: native | tex_annotation | pdf_text | image_model | manual
diagnostics: RecognitionDiagnostics | None
```

`RecognitionDiagnostics` сохраняет `raw_latex`, `layout_confidence` и типизированные `RuleHitDiagnostic` (`rule`, `kind`, `detail`, `error`). Эти данные нужны для review и не заменяют итоговые `mathml`/`latex` или основной `Provenance`.

Инварианты:

- корень — `<math>` в namespace `http://www.w3.org/1998/Math/MathML`;
- MathML содержит выражение;
- XML разбирается безопасно;
- MathML проходит валидацию до включения в `BookDocument.formulas`;
- `latex` дополнителен и не заменяет обязательный MathML;
- raw model output, RuleHit и PNG candidate сохраняются в review/artifacts, но не обязаны загромождать компактную доменную projection;
- для EPUB допускается page + flow anchors; обязательный физический PDF page не является универсальным инвариантом.

Неуспешная формула остаётся candidate/issue с Location и crop, но не попадает в список успешных `Formula` с пустым MathML.

## 9. Figure, Table и Cover

### 9.1. Figure

```text
LocatedElement
semantic_kind: illustration | scheme | chart | other
media_kind: raster | vector | mixed
alt_text: str | None
width_px / height_px: int | None
assets.original / svg / preview_png: ArtifactRef | None
```

`semantic_kind` и `media_kind` не смешиваются. Схема — это `Figure(semantic_kind="scheme")`; отдельный несовместимый класс `Scheme` не нужен, если у неё нет дополнительного поведения.

### 9.2. Table

```text
LocatedElement
assets.preview_png: ArtifactRef | None
text: str | None
html: str | None       # после MVP / если native table доступен
cells: ... | None      # после MVP
```

MVP требует регион, Location, preview и caption/number при наличии. Произвольный текст региона не должен выдаваться за корректно распознанную табличную структуру.

### 9.3. Cover

```text
LocatedElement
cover_kind: front | back | other
assets.original / preview_png
```

PDF front cover может быть представлен рендером первой подтверждённой обложечной страницы. EPUB cover предпочтительно извлекается по OPF `cover-image`/properties, а не по предположению о первом попавшемся изображении.

## 10. BookDocument

Целевые поля:

```text
schema_version: str
book_id: str
source: SourceInfo
bibliography: BibRecord
formulas: list[Formula]
figures: list[Figure]
tables: list[Table]
covers: list[Cover]
toc: list[TocNode]
pagination: PaginationProfile | None
issues: list[ExtractionIssue]
stats: RunStats | structured dict на переходный период
extensions: dict[str, JSONValue]
```

`TocNode` должен принадлежать общему/domain schema layer, а не заставлять итоговую модель зависеть от evidence `ir.py`.

Перекрёстные ссылки появятся в полной версии как отдельный тип с source/target Location или element id. Текущий `BookReference` не должен неявно использоваться для всех видов ссылок.

## 11. Пример полного JSON

Пример иллюстрирует смысл, но после реализации нормативной становится сгенерированная JSON Schema:

```json
{
  "schema_version": "2.0",
  "book_id": "0123456789ab",
  "source": {
    "file": "book.epub",
    "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
    "format": "epub"
  },
  "bibliography": {
    "cite_key": "ivanov_2026_0123456789ab",
    "title": "Пример книги",
    "authors": [{"family": "Иванов", "given": "Иван Иванович", "raw": "И. И. Иванов"}],
    "publication_kind": "учебник",
    "year": 2026,
    "publisher": "Пример",
    "locations": ["Москва"],
    "identifiers": {"isbn": ["9785000000007"], "udc": ["51"], "bbk": ["22.1"]}
  },
  "formulas": [
    {
      "id": "formula_ch01_math01",
      "mathml": "<math xmlns='http://www.w3.org/1998/Math/MathML'><mi>x</mi></math>",
      "latex": "x",
      "mathml_source": "native",
      "location": {
        "block_idx": 12,
        "page": {"page_index": 3, "page_number": 4, "printed_label": null, "kind": "synthetic"},
        "flow": {"spine_index": 1, "href": "text/ch01.xhtml", "epub_cfi": "epubcfi(...)"},
        "vertical_zone": "top"
      },
      "provenance": {"extractor": "formula.epub", "method": "mathml_native", "confidence": 1.0, "needs_review": false}
    }
  ],
  "figures": [],
  "tables": [],
  "covers": [],
  "pagination": {"profile_id": "chromium-800x1200-font1", "engine": "chromium", "viewport_width": 800, "viewport_height": 1200, "font_scale": 1.0},
  "issues": []
}
```

## 12. BibLaTeX mapping

| BookDocument | BibLaTeX |
|---|---|
| `title` | `title` |
| `authors` | `author`, с корректным разделением `and` |
| `publication_kind` | `entrysubtype` или задокументированное custom field после проверки потребителя |
| `year` | `year` |
| `publisher` | `publisher` |
| `locations` | `location` |
| `identifiers.isbn` | `isbn` |
| `identifiers.udc` | `udc` — custom field |
| `identifiers.bbk` | `bbk` — custom field |
| `cite_key` | entry key |

Требования к exporter:

- не экранировать весь Unicode в потерянную форму;
- корректно экранировать BibLaTeX special characters;
- не разделять ФИО внутри одного автора на несколько `and`;
- оборачивать фамилии/организации при необходимости;
- использовать детерминированный cite key;
- выполнять parse round-trip в тестах.

Формулы, figures, tables, covers и coordinates в `.bib` не включаются. Они находятся в `book.json` и `assets/`.

## 13. Версионирование и совместимость

- Четырёхполевая `Formula(title, page, mathml, number)` больше не является доменной схемой: в schema 2.0 `BookDocument.formulas` содержит полную доменную `Formula`.
- Для потребителей компактного четырёхполевого JSON создана явная проекция `SimpleFormulaProjection` (`book_meta.models.projections`).
- Изменение обязательных полей, Location или enums требует повышения `schema_version` и migration note; переход 1.0 → 2.0 описан в [`migration-2.0.md`](migration-2.0.md).
- JSON Schema генерируется из моделей и проверяется в CI; вручную поддерживаемая независимая копия схемы не должна расходиться с кодом.
- Неизвестные extensions сохраняются при round-trip там, где это безопасно и предусмотрено моделью.
