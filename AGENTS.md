# AGENTS.md — правила работы с book-meta

Этот файл предназначен для coding-агентов и новых разработчиков. Он описывает порядок работы и инварианты, но не заменяет ТЗ и ADR.

## 1. Обязательное чтение

Перед архитектурными изменениями прочитайте в этом порядке:

1. [`docs/specification.md`](docs/specification.md) — нормативное ТЗ и критерии MVP.
2. [`docs/architecture.md`](docs/architecture.md) — целевой flow и границы модулей.
3. [`docs/domain-model.md`](docs/domain-model.md) — данные, Location, MathML, candidates.
4. [`docs/adr/0001-dual-track-pipeline.md`](docs/adr/0001-dual-track-pipeline.md) — почему Paged/DOM tracks.
5. [`docs/adr/0002-epub-pagination.md`](docs/adr/0002-epub-pagination.md) — страницы EPUB.
6. [`docs/formulas.md`](docs/formulas.md) и [`docs/testing.md`](docs/testing.md) — для соответствующих задач.
7. [`todos.md`](todos.md) — актуальный backlog и прежние рабочие заметки.

`docs/architecture.md`, `domain-model.md` и `formulas.md` содержат **целевые** контракты. Не утверждайте, что они уже реализованы, не проверив код. `README.md` показывает краткий фактический статус.

## 2. Перед изменениями

```bash
git status --short --branch
uv sync --extra dev
uv run pytest -q
```

- Сохраняйте чужие незакоммиченные изменения; не используйте `git reset --hard`, `git checkout --` или очистку untracked files без явного запроса.
- Зафиксируйте baseline tests до своих правок и отделяйте существующие failures от новых.
- Проверяйте текущий код, а не только документацию и названия файлов.
- Не делайте большое переписывание, если задачу можно решить небольшим vertical slice.
- Не меняйте `uv.lock`, если зависимости фактически не изменились.

## 3. Фактический проект сейчас

Python ≥ 3.11, Pydantic 2, PyMuPDF, Pillow, latex2mathml; Paddle — optional heavy dependency.

Реализован преимущественно PDF formula tracer:

```text
CLI → PDF/Layout → BookIR → FormulaCandidate → MathML → BookDocument → JSON
```

EPUB, DjVu, BibLaTeX, bibliography extraction и review пока являются заглушками или неполными. Наличие модели/документации не означает наличие extractor.

Основные пакеты:

| Путь | Назначение |
|---|---|
| `src/book_meta/pipeline.py` | Текущий composition root/open→read→extract→assemble |
| `src/book_meta/ingest.py` | Проверка файла и source info |
| `src/book_meta/ir.py` | Evidence IR и blocks |
| `src/book_meta/models/` | Итоговые Pydantic-модели |
| `src/book_meta/readers/` | Source/layout contracts и PDF adapter |
| `src/book_meta/extractors/` | Текущий formula cascade |
| `src/book_meta/rules/` | Region/LaTeX rules и checks |
| `src/book_meta/exporters/` | JSON и заглушки других exports |
| `src/book_meta/utils/` | Rendering, Paddle runtime, MathML helpers |
| `tests/` | Unit и tracer tests с fake Paddle |

`docs/diagrams/code-map.md` и drawio-файлы — исторические snapshots; не используйте их как актуальный API.

## 4. Архитектурные запреты

### Данные

- Не помещайте итоговые `Formula`/`Figure` внутрь `Block`.
- Не удаляйте Location, bbox, Provenance, issues или crops ради компактного output. Создайте export projection.
- Не используйте один `raw: dict` как замену всей типизированной доменной схеме. Format-specific evidence может оставаться в raw BookIR.
- Не возвращайте `NaN` как стандартную JSON confidence; неизвестно → `None`.
- Не выдумывайте значения отсутствующих полей.

### Источники и зависимости

- Не передавайте в format-neutral extractor только `pdf_path`, если нужен `BookSource`/PageSource/AssetSource.
- Не создавайте второй renderer в formula cascade.
- Не запускайте Paddle/layout/OCR для native-only EPUB.
- Не превращайте EPUB в PDF как единственный обязательный путь.
- `rules` не должны зависеть от concrete `readers` или `extractors`.
- Доменные models не должны импортировать ML/PDF backends.
- Тяжёлые зависимости импортируйте лениво внутри adapters.

### Формулы

- Каждая успешная Formula должна иметь валидный MathML; raw LaTeX недостаточен.
- Native MathML не конвертируйте в LaTeX и обратно без необходимости.
- Ошибка одной формулы не должна ронять книгу; создайте structured issue и review evidence.
- Проверяйте количество recognizer outputs; обычный `zip` не должен молча скрывать потери.
- Сохраняйте страницу, `top/middle/bottom`, исходный bbox и CFI для EPUB.

### Библиография и сеть

- Не реализуйте resolver как последовательность перезаписывающих присваиваний.
- Сохраняйте кандидаты, источник, уверенность и конфликт.
- Online вызывается только для missing/uncertain полей MVP и только при разрешённой сети.
- Online candidate не перезаписывает молча уверенный внутренний результат.
- Не добавляйте из интернета произвольные сведения, которых не ожидается в книге.
- Не помещайте credentials в provenance, issues, fixtures или logs.

### Ошибки и resources

- Не заменяйте structured issues одним логом.
- Не используйте широкий `except Exception: pass`.
- Source/renderer должны иметь понятный lifecycle и закрываться.
- Ошибка записи output не должна выглядеть как успешный прогон.

## 5. Стиль реализации

- Сохраняйте существующие имена и стиль рядом с изменяемым кодом; для новых модулей используйте английские идентификаторы, а документацию при необходимости пишите на русском.
- Используйте типы и Pydantic validation. Protocol/ABC — для поведения с несколькими реализациями; обычные stateless helpers могут оставаться функциями.
- Не создавайте классы только ради соблюдения «ООП» и не добавляйте DI-фреймворк.
- Registries должны быть небольшими и явными. Python entry points — только если действительно нужны third-party plugins.
- Pydantic defaults предпочтительно создавать через `Field(default_factory=...)`; dataclass mutable defaults — только через `field(default_factory=...)`.
- Доменная схема версионируется. Не меняйте `schema_version` без migration note и tests.
- Новые стабильные issue codes документируйте.

## 6. Как выполнять функциональные задачи

Предпочтителен vertical slice:

```text
требование → минимальная модель → adapter/extractor → candidate/result
→ resolver/assemble → export → tests → docs
```

Примеры:

- **BibLaTeX:** сначала тестовый BookDocument → exporter → escaping/round-trip, затем реальные metadata candidates.
- **EPUB:** OPF/DOM → BookIR → native MathML → FlowAnchor → assets → pagination, без Paddle на первом срезе.
- **DjVu:** DjVuLibre backend → общий PagedBookReader, а не новый отдельный formula pipeline.
- **Figures/tables:** сначала Location + asset + caption/number, затем более глубокое recognition.

Для изменений resolver/model/rules нужен сравнительный golden baseline, если корпус уже существует.

## 7. Тесты и CI

- Базовый запуск: `uv run pytest -q`.
- Реальные ML-веса, GPU, browser и network не должны требоваться для обязательного быстрого suite.
- Используйте fake Paddle/renderer/OCR/provider для внутренней логики.
- Добавляйте success и failure tests; проверяйте issues и частичные результаты.
- При изменении источника добавляйте общий source contract test.
- При изменении exporter проверяйте Unicode, determinism и round-trip.
- Не оставляйте self-fulfilling xfail, который сам выбрасывает ожидаемое исключение.
- Не сохраняйте тесты, требующие EPUB/DjVu быть stubs, после их реализации.
- Обновляйте `.github/workflows/ci.yml`: setup Python без pytest не является проверкой проекта.

Подробности: [`docs/testing.md`](docs/testing.md).

## 8. Документация

После изменения:

- обновите фактический статус в README, если возможность стала доступна;
- обновите architecture/domain/formulas, если изменился контракт;
- измените ТЗ только при изменении требований, а не для подгонки под незавершённый код;
- новое значимое архитектурное решение оформляйте как ADR;
- перенесите выполненный пункт в backlog в завершённые или удалите только его, не переписывая чужие заметки;
- явно перечислите оставшиеся ограничения в своём отчёте.

## 9. Definition of Done

- Изменение соответствует ТЗ/ADR или документированно меняет решение.
- Нет новых обратных зависимостей и скрытых format-specific обходов.
- Location/Provenance/issues/assets не потеряны.
- Добавлены релевантные tests; baseline failures не выдаются за свои исправления.
- Быстрый test suite проходит; дополнительные проверки явно перечислены.
- README/docs/todos не противоречат коду.
- Чужие изменения сохранены.
