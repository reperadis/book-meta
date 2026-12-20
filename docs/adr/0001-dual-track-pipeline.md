# ADR 0001: Paged/DOM tracks и объединение кандидатов

**Статус:** принято
**Дата:** 2026-12-20
**Связанные документы:** [`../specification.md`](../specification.md), [`../architecture.md`](../architecture.md)

## Контекст

Проект должен одинаково хорошо поддерживать два разных вида источников:

1. PDF/DjVu, преимущественно сканы, где нужны рендеринг, layout detection, OCR и image recognition.
2. EPUB, где уже существуют OPF, DOM, native MathML, SVG, images, anchors и assets.

Дополнительные условия:

- обязательный MathML;
- страница и вертикальная зона каждого элемента;
- ограниченные GPU и необязательные тяжёлые зависимости;
- библиографические значения могут конфликтовать между container metadata, титулом, колофоном, OCR и online providers;
- online используется только как fallback;
- требуется расширяемость форматов, элементов и exporters.

Единый фактически PDF-ориентированный pipeline либо заставляет EPUB проходить ненужные стадии, либо заполняется условиями по формату. Независимые pipeline для каждого расширения, наоборот, дублируют PDF/DjVu, MathML, Location, подписи и resolver.

## Решение

Использовать **модульный монолит с Ports and Adapters** и двумя контурами обработки:

```text
                         ┌─ Paged track ─────────────────┐
Book → Source capabilities┤ PDF/DjVu: render/layout/OCR  ├─→ candidates ─┐
                         └───────────────────────────────┘               │
                                                                          ├→ resolve → BookDocument
                         ┌─ DOM track ───────────────────┐               │
Book → Source capabilities┤ EPUB: OPF/DOM/MathML/assets  ├─→ candidates ─┘
                         └───────────────────────────────┘
```

Ключевые решения:

1. **Fork/Join:** Paged и DOM tracks возвращают общие `FieldCandidate`, `ElementCandidate`, `ExtractionIssue` и evidence.
2. **Blackboard для библиографии:** extractors не перезаписывают `BibRecord`; они независимо публикуют кандидаты, а `MetadataResolver` выбирает итог.
3. **Chain of Responsibility для формул:** native MathML → TeX annotation → PDF text layer → image model; каждый успешный результат приводится к валидному MathML.
4. **Strategy/Registry:** readers, renderers, OCR, recognizers, providers и exporters заменяются через небольшие контракты.
5. **Assembler:** только он создаёт итоговый `BookDocument` после validation/resolution; он не выполняет OCR или recognition.
6. **Workflow/checkpoints:** могут быть добавлены позже вокруг тех же стадий без перехода к микросервисам.

## Рассмотренные альтернативы

| Вариант | Оценка | Причина |
|---|---:|---|
| Улучшенный линейный Pipeline | 8/10 | Прост и близок к текущему коду, но EPUB/scans и online fallback приводят к большому количеству условий. |
| **Paged/DOM tracks + candidates** | **9,5/10** | Лучше всего соответствует источникам и сохраняет текущие инвестиции в PDF/Paddle. |
| DAG/Workflow с checkpoints | 8,5/10 для зрелой версии | Полезен для длинных книг и resume, но избыточен как первая реализация MVP. |
| Независимые pipeline по расширениям | 6/10 | Быстрый старт ценой дублирования и расхождения доменной логики. |
| Docling/Paddle DocumentModel как центр | 5,5/10 | Может ускорить PDF, но не решает EPUB, MathML-контракт, provenance и библиографический resolver. |
| Микросервисы/очереди | 2/10 для MVP | Инфраструктурная сложность не соответствует локальному учебному проекту. |

Docling, PP-Structure и другие document-AI инструменты разрешены как отдельные Strategy-backends внутри Paged track после сравнения на golden corpus.

## Последствия

### Положительные

- EPUB не запускает ненужные layout/OCR/GPU.
- PDF и DjVu используют общий страничный код.
- Native MathML не проходит lossy round-trip.
- Online provider является ещё одним источником кандидатов, а не особой веткой записи в итоговую модель.
- Extractors и exporters можно тестировать отдельно.
- Существующие `BookIR`, `FormulaCandidate`, Paddle adapters и RuleSet сохраняются.

### Отрицательные и ограничения

- Нужны общие candidate-контракты и аккуратный `MetadataResolver`.
- Для EPUB pagination необходимо связывать DOM-элементы с rendered page/bbox.
- При использовании native и visual evidence одновременно требуется deduplication.
- Ошибочный resolver может выбрать правдоподобное, но неверное значение; все кандидаты и причина выбора должны оставаться доступными.

## Правила реализации

- Нельзя выбирать track только по расширению, если capabilities уже известны: PDF может быть born-digital, EPUB — fixed-layout, DjVu — с текстовым слоем.
- Нельзя создавать отдельные `PdfFormula`, `EpubFormula`, `DjvuFormula` без доменной необходимости.
- Нельзя передавать в extractors только `pdf_path`; используются `BookIR` и source capabilities.
- Нельзя делать online запрос до оценки внутренних кандидатов.
- Нельзя вводить микросервисную инфраструктуру ради этого решения.
