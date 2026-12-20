# Migration note: доменная схема 2.0 (P1)

**Дата:** 2026-12-20
**Предыдущая версия:** `schema_version = "1.0"`
**Новая версия:** `schema_version = "2.0"`

Схема 2.0 приводит Pydantic-модели к контрактам [`domain-model.md`](domain-model.md):
полная доменная `Formula`, общий `LocatedElement`, `Location` с `PageAnchor`/`FlowAnchor` и
вертикальной зоной, structured issues, typed candidates, `Table`/`Cover`, а также явные
артефакты и lifecycle источников.

## Что изменилось

### Formula и export projection

- Вместо четырёхполевой `Formula(title, page, mathml, number)` используется полная доменная
  модель `LocatedElement` + `mathml`, `latex`, `mathml_source`, `diagnostics`.
- Поля `LocatedElement`: `id`, `location`, `number`, `number_raw`, `title`, `caption`,
  `assets`, `provenance`, `issues`.
- `mathml_source`: `native | tex_annotation | pdf_text | image_model | manual`.
- Страница больше не лежит в `Formula.page`: используйте `formula.location.page.page_number`
  (или `page_index`/`printed_label`/`kind`).
- Для потребителей старого компактного JSON добавлена явная проекция
  `book_meta.models.projections.SimpleFormulaProjection.from_formula(formula)`
  с полями `title`, `page`, `mathml`, `number`. Полный `BookDocument` в `book.json`
  остаётся полным и не урезается ради проекции.
- Каждая успешная `Formula` проходит проверку MathML (well-formed XML, корень `<math>` в
  MathML namespace, непустое выражение, запрет `DOCTYPE`/`ENTITY`). Ошибка MathML не
  добавляет формулу в `BookDocument.formulas`, а превращается в `ExtractionIssue` с Location и
  ссылкой на crop, если он был сохранён.

### Location, Rect и Provenance

- `Rect` валидирует диапазон `0..1` и порядок координат.
- `PageAnchor`: `page_index`, `page_number`, `printed_label`, `kind` (`physical`, `page_list`,
  `fixed_layout`, `synthetic`), `bbox`. `page_number` по умолчанию выводится как
  `page_index + 1`.
- `Location`: `block_idx` и `order` стали необязательными (для flow-only/candidate случаев),
  добавлены `flow` (`FlowAnchor`) и `vertical_zone` (`top | middle | bottom`). Зона
  вычисляется по `page.bbox.cy` и проверяется на согласованность с явно переданным значением.
- `FlowAnchor` требует относительный `href` без `..` и абсолютных путей.
- Принятый доменный элемент (`LocatedElement`) обязан иметь `page` anchor (включая synthetic)
  и `vertical_zone`; EPUB-формула может иметь synthetic page + flow/CFI, физический PDF page
  не является универсальным требованием.
- `Provenance` расширен полями `version`, `evidence_location`, `provider`, `source_query`,
  `fetched_at`; `confidence` — `float 0..1` или `None`; неизвестное значение не кодируется
  `NaN`.

### Diagnostics

- Добавлен `ExtractionIssue`: `code`, `stage`, `severity`, `message`, `object_id`,
  `location`, `provenance`, `details`.
- `BookDocument.issues` — источник истины; `BookDocument.warnings` оставлен как
  compatibility projection строк из issues.
- Стабильные коды, добавленные в P1:
  `formula_empty_output`, `formula_mathml_invalid`, `formula_latex_check_failed`,
  `formula_number_invalid`, `formula_location_missing`, `formula_validation_failed`,
  `formula_recognition_unavailable`, `formula_candidate_unmatched`, `formula_crop_failed`,
  `formula_render_failed`, `formula_region_filtered`, `recognizer_failed`,
  `recognizer_result_count_mismatch`, `asset_extraction_failed`, `formula_rule_failed`,
  `formula_region_missing`, `formula_region_invalid`, `formula_candidate_missing`.
- `RecognitionDiagnostics` сохраняет `raw_latex`, `layout_confidence` и `RuleHitDiagnostic`.
  Ошибки LaTeX/region rules получают код `formula_rule_failed` и приводят к `needs_review=True`.
- В текущем P0/P1-срезе `cascade.extract()` использует только model path. Дешёвые helpers не
  вызываются; каждый regionless/locationless/unmatched MATH block получает structured issue.

### BookDocument

- `schema_version` повышен до `"2.0"`.
- `source` типизирован как `SourceInfo` (`file`, `sha256`, `format`, `size`).
- Добавлены поля `tables`, `covers`, `pagination`, `issues`, `extensions`.
- `toc` использует доменный `book_meta.models.toc.TocNode`; `BookDocument` больше не
  импортирует evidence-модуль `book_meta.ir`.
- Переходное поле `references` удалено из `BookDocument`; `BookReference` оставлен в
  `models/bibliography.py` до появления отдельного типа перекрёстных ссылок.

### Table, Cover, Figure, Artifacts

- Добавлены `Table` (`text`, `html`, `cells`) и `Cover` (`cover_kind`).
- `Figure`: вместо одного `kind` используются `semantic_kind`
  (`illustration | scheme | chart | other`) и `media_kind` (`raster | vector | mixed`).
- Добавлены `ArtifactRef` (относительный путь, media type, размер, sha256) и `ElementAssets`
  (`original`, `svg`, `preview_png`, `crop_png`).
- `ArtifactStore` сохраняет PNG-кропы формул в `<out_dir>/assets/formulas/` и возвращает
  относительные ссылки в `Formula.assets`.

### Bibliography и candidates

- `Person`: `family` и `given` необязательны, `raw` обязателен.
- `FieldCandidate[T]` — generic-модель с `value`, `provenance`, `location`, `raw_value`,
  `normalization_notes`. Поле `prov` переименовано в `provenance`.
- Добавлен `ResolutionDecision`; `BibRecord` получил `publication_kind`, `locations`
  (вместо `address`), `resolutions`, `extensions`, а также `identifiers` с
  `default_factory`.
- `BookIdentifiers` сохраняет `isbn`, `udc`, `bbk` и дополнительные идентификаторы.

### Слои и lifecycle

- `Region`/`RegionKind`/`TEXT_LIKE` перенесены в нейтральный `book_meta.ir`;
  `book_meta.readers.layout_base` оставляет реэкспорт для совместимости.
- `rules` больше не импортирует `extractors`: `extract_tag_from_latex` перенесён в
  `book_meta.rules.latex`, `extractors.formulas.numbering` оставляет реэкспорт.
- `BookSource` получил `capabilities` (`SourceCapabilities`), `render_page`, `close` и
  context manager. `PageRenderer` получил `close` и context manager.
- Composition root (`pipeline.run`) создаёт один renderer на прогон и закрывает source/renderer
  в `finally`; formula cascade использует `source.capabilities.render` и
  `source.render_page`, не создавая второй renderer и не обходя source через путь к файлу.

## Как мигрировать потребителям

1. Читать `formula.location.page.page_number` вместо `formula.page`.
2. Если нужен прежний четырёхполевой JSON — использовать `SimpleFormulaProjection.from_formula`.
3. Читать `doc.issues` (structured) вместо `doc.warnings`; `warnings` оставлен для совместимости.
4. Использовать `formula.provenance`, `formula.issues`, `formula.assets.crop_png`,
   `formula.location.block_idx`/`page.bbox`/`vertical_zone`.
5. В `BibRecord` заменить `address` на `locations` и `FieldCandidate.prov` на `provenance`.
6. Проверять `doc.schema_version == "2.0"`.
