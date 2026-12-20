# Формулы: evidence, каскад и MathML

**Статус:** целевой контракт с пометками о текущей реализации
**Нормативные требования:** `MVP-MATH-001`…`MVP-MATH-005` в [`specification.md`](specification.md)
**Доменная схема:** [`domain-model.md`](domain-model.md)

## 1. Основной принцип

Формула проходит три состояния:

```text
Evidence из BookIR
  → FormulaCandidate / RawFormula
  → валидная доменная Formula с MathML + Location + Provenance
```

`BlockKind.MATH` означает только предположение detection, что здесь находится формула. Это ещё не успешный результат.

В текущем P0/P1-срезе активна **только модельная ветка PDF**. Дешёвые helpers Native MathML, TeX annotation и PDF text оставлены для следующих этапов, но из `cascade.extract()` не вызываются; поэтому смешанная cheap/model очередь отсутствует. Модельная ветка создаёт полную доменную `Formula` с MathML, Location/bbox/vertical_zone, Provenance, `RecognitionDiagnostics` (raw LaTeX, layout confidence, RuleHit), issues и crop ref в `ArtifactStore`. Расширенная MathML validation/security (allowlist элементов, внешние ссылки, foreign content) осознанно отложена и не считается выполненной.

## 2. Источники evidence

| Источник | Evidence | Предпочтительный путь |
|---|---|---|
| EPUB `<math>` | MathML XML, CFI/DOM anchor | Native MathML → validate/normalize |
| EPUB `<annotation encoding="application/x-tex">` | LaTeX + родительский MathML | Сначала проверить явный TeX/native MathML согласно политике качества |
| EPUB `alt`, `data-tex` | Строка-кандидат | Validate LaTeX → convert MathML |
| EPUB image/SVG | Asset ref, alt, DOM location | Native text при наличии, иначе image model |
| PDF text layer | Текст внутри formula bbox | Восстановление LaTeX только при достаточной уверенности |
| PDF/DjVu scan | Page render + formula Region | Crop → image model → LaTeX → MathML |
| Formula number region | Соседний `formula_number`, span/eqno | Связывание по странице и геометрии |
| Соседний текст | Paragraph/caption/context | Название, контекст и review |

Наличие `raw["text_layer"]` не означает, что строку можно безопасно считать LaTeX. Например, `E = mc2` требует восстановления структуры, а не простого оборачивания в `$...$`.

## 3. Каскад Chain of Responsibility

```mermaid
flowchart TD
    B["MATH block"] --> N{"Есть native MathML?"}
    N -->|"да"| NV["Безопасный XML parse<br/>validate / normalize MathML"]
    NV -->|"валиден"| DONE["Formula.mathml"]
    NV -->|"нет / повреждён"| T
    N -->|"нет"| T{"Есть явный TeX?"}

    T -->|"да"| TC["LaTeX checks<br/>latex2mathml<br/>MathML validation"]
    TC -->|"валиден"| DONE
    TC -->|"нет"| TXT

    T -->|"нет"| TXT{"Подходит PDF text layer?"}
    TXT -->|"да"| TXC["Восстановление LaTeX<br/>checks → MathML → validation"]
    TXC -->|"валиден"| DONE
    TXC -->|"нет"| Q
    TXT -->|"нет"| Q["Очередь image model"]

    Q --> CROP["Render page + crop"]
    CROP --> MODEL["FormulaRecognizer<br/>bounded batch"]
    MODEL --> LC["RuleSet: transforms + checks"]
    LC --> MC["latex2mathml<br/>MathML validation"]
    MC -->|"валиден"| DONE
    MC -->|"ошибка"| ISSUE["ExtractionIssue + review<br/>crop + raw output + Location"]

    DONE --> ENRICH["Number / title / context<br/>Location + Provenance + crop ref"]
```

### Порядок native MathML и TeX annotation

Если `<math>` содержит и валидный MathML, и TeX-аннотацию:

- MathML является основным структурным результатом;
- TeX может быть сохранён в `Formula.latex`;
- не нужно конвертировать MathML → LaTeX → MathML;
- при конфликте представлений сохраняется issue, а не производится молчаливая подмена;
- если native MathML повреждён, TeX становится fallback.

## 4. Промежуточные типы

### 4.1. RawFormula

Используется для дешёвых веток до окончательного принятия:

```text
latex: str
source: tex_annotation | pdf_text | ...
raw evidence ref
issues
```

Он не должен попасть в `BookDocument` без MathML conversion/validation.

### 4.2. FormulaCandidate

Текущий `FormulaCandidate` уже содержит полезные данные:

- page index и bbox;
- raw/final LaTeX;
- confidence и layout confidence;
- issues и RuleHit;
- PNG crop.

Эти данные нельзя отбрасывать без сохранения в доменном результате, issues или review artifacts.

Проверки обязаны учитывать:

- пустой результат;
- несоответствие числа outputs числу crops;
- исключение recognizer на странице/batch;
- ошибку LaTeX rules;
- ошибку `latex2mathml`;
- невалидный номер после нормализации;
- отсутствие page/flow Location.

## 5. Image model path

```text
BookIR Regions
  → region rules
  → formula regions, сгруппированные по страницам
  → render page при formula_dpi
  → crop с небольшим padding
  → bounded recognize_batch
  → LaTeX transforms
  → LaTeX checks
  → MathML conversion + validation
```

### Правила производительности

- Layout не запускается повторно: используются регионы BookIR.
- Renderer предоставляется source/extraction context; новый path-based renderer не создаётся в середине cascade.
- Один batch на всю книгу не требуется. Страничный bounded batch ограничивает память и является целевым поведением по умолчанию.
- DPI, model size и batch size настраиваются.
- Страница без подходящих formula regions не рендерится для formula model.
- EPUB native MathML не запускает image model.

### Правила отбора регионов

Region rules могут отбрасывать:

- низкую confidence;
- вырожденные bbox;
- формулы в header/footer;
- inline-формулы, если эта обработка отключена конфигурацией.

Каждое отбрасывание должно учитываться в RuleHit/stats. Нельзя молча потерять формулу между reader, rules, recognizer и assembler.

## 6. MathML contract

Успешный `Formula.mathml`:

1. является well-formed XML;
2. имеет корень `<math>`;
3. использует namespace `http://www.w3.org/1998/Math/MathML`;
4. содержит непустое выражение;
5. не содержит опасных внешних entities/загрузок;
6. сериализуется в JSON без потери структуры.

Проверка LaTeX до conversion полезна, но не заменяет проверку итогового MathML. `pylatexenc` может использоваться как дополнительный parser/check, но не доказывает математическую корректность.

Ошибка конвертации не должна приводить к:

- пустому `<math/>`;
- тексту ошибки вместо MathML;
- исчезновению всей книги;
- принятию raw LaTeX как успешного MathML-результата.

## 7. Номер, название и контекст

Приоритет номера:

1. соседний `formula_number` region или DOM span/eqno;
2. `\tag{...}` / `\tag*{...}` в исходном LaTeX;
3. другой явный evidence.

Геометрическое связывание PDF/DjVu номера обычно использует:

- ту же страницу;
- положение справа от формулы;
- близость по вертикали;
- допустимый шаблон номера.

Номер нормализуется без внешних скобок, но `number_raw` может сохранять исходник. Невалидный номер лучше отправить в review, чем ронять уже успешный MathML.

Для review и последующего title extraction следует сохранять ограниченный `context_before`: ближайший предшествующий текст в reading order. Контекст не должен автоматически становиться названием формулы без evidence.

## 8. Location

Для каждой успешной формулы сохраняются:

- стабильный element id;
- `block_idx` исходного MATH block;
- page index/number/kind;
- printed page label при наличии;
- flow/CFI для EPUB;
- bbox внутри системы;
- `top/middle/bottom` для вывода;
- crop asset ref.

Для reflowable EPUB page является synthetic и связана с PaginationProfile. Нельзя требовать только физический PDF page и тем самым сделать EPUB-формулу непредставимой.

## 9. Review и артефакты

Для неуспешной или неуверенной формулы review должен содержать:

```text
book_id / formula_candidate_id
page + vertical_zone + flow anchor
PNG crop
raw LaTeX, если был
normalized LaTeX, если был
MathML/conversion error
RuleHit / issues
model/layout confidence и их происхождение
```

Одна ошибка обрабатывается независимо от остальных формул. В итоговые `BookDocument.formulas` попадают только валидные Formula; review показывает неполноту результата.

## 10. Границы модулей

Целевое распределение:

| Модуль | Ответственность |
|---|---|
| `readers/` | Найти/прочитать evidence, DOM/regions, предоставить render/assets |
| `rules/` | Преобразования и checks без зависимости от concrete readers/models |
| `extractors/formulas/` | Каскад, recognition, numbering, candidate creation |
| `models/formula.py` | Инварианты итоговой Formula |
| `utils/mathml.py` | Conversion/validation helpers без знания pipeline |
| `ArtifactStore` | PNG и другие бинарные артефакты |
| `exporters/review.py` | Представление уже полученных issues/assets |

`rules` не импортируют helper из `extractors` (разбор `\tag` перенесён в `rules/latex.py`); `Region`/`RegionKind` находятся в нейтральном `book_meta.ir`.

## 11. Обязательные тесты

- native MathML без вызова модели;
- native MathML + TeX annotation без round-trip;
- fallback после повреждённого native MathML;
- invalid TeX → следующая ветка;
- пустой model output;
- malformed MathML/XML;
- model exception на одной странице;
- output count меньше/больше числа crops;
- несколько формул с одинаковыми/похожими bbox;
- formula number из region и из tag;
- invalid number не уничтожает остальные результаты;
- сохранение block_idx/bbox/zone/provenance/crop;
- EPUB formula с page + flow anchors;
- отсутствие Paddle import в native-only EPUB сценарии;
- MathML round-trip через BookDocument JSON.

Подробная тестовая стратегия: [`testing.md`](testing.md).
