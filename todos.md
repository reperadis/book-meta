# Актуальный backlog

Нормативные требования: [`docs/specification.md`](docs/specification.md). Целевой flow: [`docs/architecture.md`](docs/architecture.md). Правила для агентов: [`AGENTS.md`](AGENTS.md).

Выполняем работы короткими вертикальными срезами. До завершения P0–P2 не наращиваем новые model-specific ветки: иначе текущие PDF-specific зависимости и несовместимые Formula contracts будут закреплены.

## Документация

- [x] Зафиксировать ТЗ и границы MVP.
- [x] Зафиксировать Paged/DOM architecture, доменную модель и MathML contract.
- [x] Добавить ADR по pipeline и EPUB pagination.
- [x] Добавить тестовую стратегию и `AGENTS.md`.
- [ ] Поддерживать README и этот backlog в соответствии с фактическим кодом после каждого vertical slice.

## P0. Восстановить воспроизводимый baseline

- [x] В `src/book_meta/pipeline.py` восстановить единое создание `renderer` до `get_layout()`/`open_book()`. Исходная ошибка использования переменной до инициализации устранена без отката соседних пользовательских изменений.
- [x] Зафиксировать исходный baseline tests: **59 passed, 2 failed, 2 xfailed**; оба failure были связаны с `renderer`.
- [x] Добавить в `.github/workflows/ci.yml` установку проекта/dev dependencies, `pytest` и CLI smoke test; добавить `uv.lock` в Git и проверить `uv sync --extra dev --frozen --dry-run`.
- [x] После исправления повторить быстрый suite без скачивания реальных ML-весов.

## P1. Стабилизировать доменные и модульные контракты

- [x] Согласовать реализацию с `docs/domain-model.md`: полная доменная `Formula` + отдельная compact export projection, если четырёхполевой JSON нужен потребителям.
- [x] Добавить/уточнить `Table`, `Cover`, structured `ExtractionIssue`, typed candidates и `BookDocument` fields. Схему версиониpировать и добавить migration note.
- [x] Реализовать базовую проверку MathML для каждой успешной Formula; EPUB Location не ограничивать обязательной физической PDF page. Расширенная validation/security вынесена за пределы среза по решению.
- [x] Сохранять `Location.block_idx`, bbox, vertical zone, Provenance, issues и crop refs до итогового результата.
- [x] Убрать обход `BookSource` в formula cascade: использовать source capabilities и один renderer на прогон.
- [x] Перенести `Region`/`RegionKind` в нейтральный IR/common layer; убрать `rules → extractors`; отделить domain `TocNode` от evidence `ir.py`.
- [x] Добавить явный lifecycle/close для source/renderers.
- [x] Пересмотреть тесты, которые закрепляют четырёхполевую Formula и постоянные EPUB/DjVu stubs; убрать self-fulfilling xfail.

### Обязательные исправления ревью P0–P1

- [x] Добавить `uv.lock` в Git; проверить frozen sync без изменений окружения.
- [x] Оставить в `cascade.extract()` только model path; дешёвые ветки не вызывать до их отдельной реализации.
- [x] Добавить `formula_region_missing`, `formula_region_invalid`, `formula_location_missing` и финальную сверку `formula_candidate_missing`.
- [x] Сохранять crop/raw diagnostics для unmatched recognizer candidates.
- [x] Проверять short/extra output в реальном `PaddleFormulaRecognizer` и преобразовывать его в `recognizer_result_count_mismatch`.
- [x] Добавить `RuleHit.error`; преобразовывать ошибки LaTeX/region rules в `formula_rule_failed` и `needs_review=True`.
- [x] Сохранять `RecognitionDiagnostics`: raw LaTeX, layout confidence и RuleHit.
- [x] Добавить regression tests для model-only, regionless/unmatched blocks, Paddle count mismatch и rule failures; текущий результат — **106 passed**.
- [ ] Расширенная MathML validation/security — **отложено по явному решению**, не блокирует текущий P0/P1-срез.

## P2. Библиография → BibLaTeX

Требования: `MVP-BIB-001`…`MVP-BIB-009`, `MVP-OUT-001`…`MVP-OUT-006`.

- [ ] Реализовать Exporter protocol/registry и CLI `--format`.
- [ ] Реализовать BibLaTeX exporter на тестовом `BookDocument`: Unicode, авторы, `entrysubtype`/publication kind, ISBN, УДК, ББК, stable cite key и parse round-trip.
- [ ] Реализовать `ExtractionResult` и `FieldCandidate` flow без последовательной перезаписи `BibRecord`.
- [ ] Извлекать PDF Info/XMP candidates; EPUB OPF подключается в P3 тем же metadata contract.
- [ ] Добавить title/imprint/colophon extractors и OCR выбранных страниц для сканов.
- [ ] Реализовать ISBN/УДК/ББК validation/normalization и MetadataResolver policy.
- [ ] Добавить offline-first online fallback только для missing/uncertain MVP fields, с cache и provider provenance.
- [ ] Собирать conflicts/unresolved fields в structured issues и review.

## P3. EPUB DOM track и native MathML

Требования: `MVP-IN-002`, `MVP-LOC-004`…`MVP-LOC-006`, `MVP-MATH-001`…`MVP-MATH-005`.

- [ ] Реализовать безопасное чтение ZIP/container/OPF/manifest/spine без Zip Slip и external entities.
- [ ] Реализовать XHTML/SVG/DOM → BookIR, reading order, TOC и assets.
- [ ] Native MathML использовать напрямую; TeX annotation сохранять/конвертировать без лишнего MathML → LaTeX → MathML.
- [ ] Добавить FlowAnchor/CFI и стабильные element ids.
- [ ] Подключить OPF candidates к P2 resolver и BibLaTeX.
- [ ] Поддержать fixed-layout/page-list.
- [ ] Прототипировать synthetic pagination по ADR 0002: profile, DOM id ↔ rendered rect/page mapping, `top/middle/bottom`.
- [ ] Проверить, что native-only EPUB не импортирует/запускает Paddle.

## P4. Элементы книги и review

- [ ] Реализовать `review.md` с issues/raw output/Location; PNG/crops уже сохраняются в `ArtifactStore` (P1).
- [ ] Реализовать общий caption/number association для formulas/figures/tables/schemes.
- [ ] Formula number из соседнего `formula_number` region/DOM, затем `\tag`; невалидный номер не ронять прогон.
- [ ] Figure extractor: raster/vector/mixed, preview/original assets, `illustration/scheme/chart/other`.
- [ ] Table model/extractor: сначала bbox, Location, preview, caption/number; cells/HTML отдельным этапом.
- [ ] Cover extractor: PDF front page evidence и EPUB OPF cover-image.
- [ ] Добавить failure injection: empty/malformed output, output count mismatch, model/asset errors и partial success.

## P5. DjVu

- [ ] Реализовать DjVuLibre adapter: `djvutxt`, `djvused`, `ddjvu` через subprocess без `shell=True`, с timeouts и dependency diagnostics.
- [ ] Подключить DjVu к общему PagedBookReader, LayoutAdapter и formula/figure/table flows без отдельного доменного pipeline.
- [ ] Добавить hidden text/outline, scan-only fixture и source contract tests.

## P6. Качество, производительность и полная версия

- [ ] Собрать golden corpus русских сканов и EPUB с эталонной разметкой; определить baseline metrics.
- [ ] Добавить magic bytes/container validation и тесты несоответствия расширения/format.
- [ ] Добавить JSON Schema generation/validation и Pydantic round-trip в CI.
- [ ] Добавить ruff, mypy и import-linter после настройки зависимостей/конфигурации.
- [ ] Добавить content-addressed checkpoints `(book_hash, stage_version, config_fingerprint)` и resume.
- [ ] Профилировать CPU/GPU memory, DPI и bounded batches на целевом оборудовании.
- [ ] Сравнить optional Docling/PP-Structure/pdfplumber/Camelot backends на golden corpus, не делая их центром архитектуры заранее.
- [ ] После MVP: редакторы/переводчики/составители, серия, полное содержимое таблиц, все перекрёстные ссылки, пакетный режим и дополнительные exporters.

---

# Прежние рабочие заметки

Ниже сохранены исходные заметки разработчиков. Они могут детализировать или дублировать актуальный backlog. Перед выполнением сверяйте их с новым ТЗ, доменной моделью и текущим кодом; не считайте упомянутые поля реализованными только потому, что они названы в заметке.

<!-- ## Брать готовый MathML из EPUB

В EPUB 3 формулы хранятся как MathML, то есть XML-описание структуры формулы. Программы, которые делают такие EPUB (MathJax, LaTeXML, pandoc), часто кладут в тот же `<math>` исходный LaTeX автора:

```xml
<math>
  <semantics>
    <mfrac><mi>a</mi><mi>b</mi></mfrac>
    <annotation encoding="application/x-tex">\frac{a}{b}</annotation>
  </semantics>
</math>
```

Строка внутри `<annotation>` и есть готовый LaTeX. Её просто читают, ничего конвертировать и распознавать не нужно. Функция получает Block, берёт block.raw["mathml"] (или атрибуты alt и data-tex у `<img>`) и возвращает строку или None. Эти данные должен положить в raw EPUB-ридер, это его задача.

По времени -- 2 часа. --> 
<!-- Пока заголовок выше игнорируем -->

## 1. Кропы формул

В extractors/formulas/cascade.py (_to_formula), models/extracted.py, exporters/json.py.

image_model.py уже возвращает PNG-кроп каждой формулы в FormulaCandidate.png, но каскад его выбрасывает. Нужно донести байты до экспортера и записать файлы рядом с book.json. Для этого в Extracted понадобится поле с кропами. В Formula поле image_path уже есть, и его надо заполнить.

Модель может уверенно выдать правдоподобный мусор. Единственный способ быстро это заметить — увидеть картинку рядом с LaTeX. Без кропов проверять результат приходится, открывая PDF на нужной странице и выискивая формулу по bbox. Кропы нужны также для пунктов 6 и 7.

## 2. context_before

В cascade.py (_to_formula), данные берутся из ir.blocks.

Для каждой формулы взять до 200 символов текста из ближайших предшествующих текстовых блоков IR. Всё нужное уже лежит в IR: блоки идут в порядке чтения, а у Location есть block_idx.

Формулы часто вводятся фразой вроде «Тогда по теореме Пифагора…». Этот текст нужен ревьюеру, чтобы понять, о чём формула, и будущему поиску названия формулы (Formula.title). Сам по себе контекст уже полезен в book.json.

## 3. Номер формулы из региона

В cascade.py, возможно новая функция рядом с numbering.py.

Сейчас номер берётся только из \tag{...} в выводе модели. Но в книгах номер (2.3) стоит справа, вне формулы, и layout-модель находит его отдельным регионом formula_number. Кроп формулы номера не содержит, поэтому модель \tag почти никогда не выдаёт. Регионы с номерами уже лежат в IR как блоки, у которых raw["region"]["kind"] == "formula_number", а текст из текстового слоя заполнен. Нужно для каждой формулы найти такой регион на той же странице, правее и примерно на той же высоте, и взять его текст. \tag остаётся запасным вариантом.

## 4. Оглавление из закладок

В readers/pdf.py (read_ir, сейчас toc=[]).

doc.get_toc() из PyMuPDF возвращает плоский список [уровень, заголовок, страница]. Из него надо собрать дерево TocNode по уровням. В block_idx положить индекс первого блока на нужной странице, а если страница не прочитана (при --pages), оставить None.

## 5. Проверка через `pylatexenc`

rules/latex.py (новая latex_check), pyproject.toml (зависимость).

Существующие проверки смотрят на структуру строки: баланс скобок, парность \left/\right, повторы, длину. pylatexenc умеет разбирать LaTeX и находит то, что простые счётчики пропускают: незакрытые окружения, неверное число аргументов у команд, прочий битый синтаксис.

документация делает latex_check обязательным для любого кандидата, и более того, дешёвый результат без проверки не принимается вообще (formulas.md, диаграмма каскада). Когда появятся ветки из аннотации и MathML, парсер станет основным фильтром, а сейчас он уже снизит число формул, которые молча уходят в итог с битым синтаксисом.
Сложность: низкая. Время: 1 ч.

## 6. Проблемы проверок в итоговом файле

Сейчас в `warnings` попадает только «needs_review». Нужно нести `issues` (сейчас пишутся только в лог и теряются) до `BookDocument.warnings`.
cascade.py, models/extracted.py, assemble.py. 
Нужно решить, где хранить сами проблемы: либо в Extracted отдельным списком, либо новым полем в Formula. Затем assemble собирает из них BookDocument.warnings.

Сложность: низкая. Время: 1 ч.

## 7. `exporters/review.py`

Формулы с `needs_review`: для каждой формулы с needs_review выводить кроп, LaTeX, проблемы. Зависит от пунктов 1 и 6.

Сложность: низкая. Время: 1,5 ч.

## 8. Библиография из метаданных контейнера

Title, Author и год из `ir.container_meta` в `BibRecord` с `Provenance(method="container_meta")`. Это первый, самый дешёвый источник из architecture §5.2.

Сложность: низкая. Время: 1 ч.

## 9. Magic bytes в `detect_format`

В ingest.py

Сейчас формат определяется только по расширению. Нужно читать первые байты: %PDF для PDF, PK для EPUB (это zip), AT&TFORM для DjVu.

Зачем: книги из скачанных архивов часто лежат без расширения, с чужим расширением или с расширением .bin. Сейчас такой файл отклоняется с «неизвестный формат», а при неверном расширении PDF уйдёт в заглушку EPUB и упадёт с непонятной ошибкой.

Сложность: низкая. Время: 0,3 ч.

## 10. Перенос `Region` в `ir/`

Убрать импорт `readers` из `rules/` (пункт из formulas.md §4)
Region описывает данные (где что нашли на странице), но лежит в readers/, то есть в слое с кодом чтения. Из-за этого rules/ зависит от readers/, хотя по схеме модулей (formulas.md §4) такой стрелки нет. Нужно перенести класс и RegionKind в ir/ и поправить импорты.

Вопреки простоте описания задания, мне кажется оно может занять больше времени, чем можно подумать изначально.

Сложность: низкая, возможно средняя. Время: 1 ч.

