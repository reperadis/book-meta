# Формулы: диаграммы

Зелёный — уже есть в репозитории, серый — TODO, жёлтый — внешняя библиотека или инструмент.

## 1. Типы и файлы (data flow)

Что превращается во что. Каждый тип лежит в своём месте и ничего не знает о соседях.

```mermaid
flowchart LR
    EPUB[("EPUB")]
    PDF[("PDF")]
    DJVU[("DjVu")]

    EPUB -->|"EpubReader"| BLK["Block (MATH)<br/>raw: MathML, alt, data-tex<br/>или байты картинки"]
    PDF -->|"PaddleLayout"| REG["Region (formula)<br/>bbox 0..1, страница"]
    DJVU -->|"render + layout"| REG
    REG -->|"правила над регионами"| REG2["Region без inline<br/>и колонтитулов"]

    BLK -->|"шаг 1–2: аннотация, MathML"| RAW["RawFormula<br/>latex, источник"]
    BLK -->|"formula image"| CROP
    REG2 -->|"render + crop"| CROP["PNG-кроп<br/>формулы"]
    CROP -->|"PP-FormulaNet"| CAND["FormulaCandidate<br/>raw_latex, latex, hits,<br/>issues, confidence"]

    RAW --> FORM["Formula<br/>latex, number, location,<br/>prov, source"]
    CAND -->|"candidate_to_formula"| FORM
    NUM["Region formula_number<br/>или tag / span.eqno"] -.->|"номер"| FORM

    FORM --> BOOK[("book.json")]
    FORM -. "TODO" .-> JSONL[("formulas.jsonl")]
    CROP -. "TODO" .-> PNG[("formulas/eq_0001.png")]

    classDef ready fill:#E1F5EE,stroke:#0F6E56,color:#04342C
    classDef todo fill:#F1EFE8,stroke:#5F5E5A,color:#2C2C2A
    classDef ext fill:#FAEEDA,stroke:#854F0B,color:#412402
    class REG,REG2,CROP,CAND,FORM,BOOK ready
    class BLK,RAW,NUM,JSONL,PNG todo
    class EPUB,PDF,DJVU ext
```

`Block` и `Region` описывают источник (где формула в книге), `Formula` — результат. Между ними промежуточные типы, чтобы каждый шаг можно было тестировать отдельно. `FormulaCandidate` нужен только для отладки модели (сырой вывод, сработавшие правила). В `Formula` и `book.json` он не попадает. Номер формулы приходит не из LaTeX, а из отдельного региона или тега, поэтому у него своя стрелка.

Сейчас для PDF работают `Region -> CROP -> CAND -> FORM -> book.json`. `FormulaCandidate.png` уже хранит кроп, но до экспорта он пока не доходит (`todos.md`, п. 1). Ветки `Block -> RAW` и номер из `formula_number` — TODO.

## 2. Каскад (control flow)

Порядок решений внутри `extract(ir, source, config)`. Два прохода: сначала дешёвые источники для всех блоков, потом модель одним batch. Дешёвый кандидат принимается только после `latex_check`; если проверка не прошла, блок уходит к следующему источнику.

```mermaid
flowchart TD
    S(["extract(ir, source, config)"]) --> LOOP

    subgraph P1["Проход 1: дешёвые источники, по одному блоку"]
        LOOP["Следующий блок MATH"] --> A{"TeX-аннотация<br/>или alt / data-tex?"}
        A -- да --> V1{"latex_check<br/>валидно?"}
        A -- нет --> M{"Есть MathML?"}
        V1 -- да --> R1["RawFormula<br/>(tex_annotation)"]
        V1 -- нет --> M
        M -- да --> C["mathml_to_latex<br/>(pandoc)"]
        M -- нет --> T{"Есть текстовый слой<br/>внутри bbox?"}
        C --> V2{"latex_check<br/>валидно?"}
        V2 -- да --> R2["RawFormula<br/>(mathml_native)"]
        V2 -- нет --> T
        T -- да --> TXT["Восстановить LaTeX<br/>из текстового слоя"]
        T -- нет --> Q["В очередь для модели"]
        TXT --> V3{"latex_check<br/>валидно?"}
        V3 -- да --> R3["RawFormula<br/>(pdf_text)"]
        V3 -- нет --> Q
        R1 --> NEXT{"Ещё блоки?"}
        R2 --> NEXT
        R3 --> NEXT
        Q --> NEXT
        NEXT -- да --> LOOP
    end

    NEXT -- нет --> PDFQ["Формулы PDF/DjVu:<br/>регионы layout тоже идут в очередь"]
    PDFQ --> B

    subgraph P2["Проход 2: модель, одним batch"]
        B["Кропы всей очереди<br/>recognize_many"] --> RL["latex_rule, потом latex_check"]
    end

    RL --> V["Проверка pylatexenc"]
    JOIN["Номер, название, контекст"]
    V --> JOIN
    R1 --> JOIN
    R2 --> JOIN
    R3 --> JOIN
    JOIN --> F(["Formula + Provenance<br/>needs_review при проблемах"])

    classDef ready fill:#E1F5EE,stroke:#0F6E56,color:#04342C
    classDef todo fill:#F1EFE8,stroke:#5F5E5A,color:#2C2C2A
    classDef ext fill:#FAEEDA,stroke:#854F0B,color:#412402
    class B,RL ready
    class S,LOOP,A,V1,M,C,V2,T,TXT,V3,R1,R2,R3,Q,NEXT,PDFQ,V,JOIN,F todo
```

Аннотация проверяется раньше MathML: она лежит внутри `<math>`, а конвертация через pandoc медленнее и менее точна. Текстовый слой PDF — следующий дешёвый источник: reader кладёт текст внутри bbox в `block.text` или `block.raw["text_layer"]`, а extractor пытается восстановить LaTeX и обязательно прогоняет `latex_check`. Любой дешёвый кандидат, не прошедший проверку, уступает следующему источнику. Модель вызывается одним batch. На CPU запуск на одной формуле расточителен, а блоки без результата заранее известны. Ошибка в одном шаге не должна ронять остальные блоки: книга большая, а прогон долгий.

В текущем коде `cascade.py` реализует проход 2 (модель) и `_to_formula`; ветки `from_tex_annotation`, `from_mathml`, `from_pdf_text_layer` пока заглушки и возвращают `None`. Проверки `pylatexenc` ещё нет (`todos.md`, п. 5).

## 3. Кто с кем разговаривает (PDF/DjVu, модельный путь)

Реализовано в `image_model.py`. Каскад (`cascade.py`) вызывает этот путь как последнюю ветку для всех формул PDF и формул в виде картинок из EPUB. Для DjVu это основной путь: скрытый текстовый слой обычно не содержит формул, поэтому формула — это картинка.

```mermaid
sequenceDiagram
    participant C as cascade.py
    participant I as image_model.py
    participant L as LayoutAdapter (PaddleLayout / IRLayout)
    participant R as RuleSet
    participant P as PageRenderer
    participant M as PaddleFormulaRecognizer

    C->>I: recognize_formulas(ir.source_path, ...)
    I->>L: regions(path, pages)
    loop каждая страница (если layout ещё не в IR)
        L->>P: render_page(layout_dpi)
        L->>L: PP-DocLayout, bbox в 0..1
    end
    L-->>I: список Region
    loop каждая страница с регионами
        I->>R: apply_regions
        R-->>I: без inline и колонтитулов
        I->>P: render_page(formula_dpi)
        I->>R: crop_png
        I->>M: recognize_many(кропы)
        M-->>I: сырой LaTeX
        I->>R: apply_latex, check_latex
        R-->>I: latex, issues, hits
    end
    I-->>C: ModelRun (FormulaCandidate, region_hits)
    Note over C: дальше: номер, Formula, needs_review
```

В pipeline `extract` передаёт `IRLayout(ir)`: регионы уже лежат в блоках `BookIR`, поэтому layout-модель второй раз не запускается и страница рендерится один раз — для кропа формулы. В `scripts/model_demo.py` используется `PaddleLayout`, который сам растеризует страницы для layout и кропов.

Зачем так:
- Две растеризации страницы с разным dpi: layout-модели хватает 150, формулам нужно 250 для чёткого кропа.
- Правила получают список регионов страницы целиком: правило «inline» должно видеть соседние текстовые регионы.
- Модель не знает про правила, правила не знают про модель. Их связывает только `image_model.py`.

## 4. Зависимости между модулями

Стрелка значит «может импортировать». Обратных стрелок быть не должно, это можно проверять в CI (`import-linter`).

```mermaid
flowchart TD
    CLI["cli, pipeline, ingest, config"]
    EXTR["extractors/<br/>formulas, bibliography, figures"]
    READ["readers/"]
    RULES["rules/"]
    ASSEMBLE["assemble.py"]
    EXPORT["exporters/"]
    IR["ir.py<br/>Block, BookIR"]
    MOD["models/<br/>Formula, Figure, BibRecord, Location"]
    UTIL["utils/"]

    CLI --> EXTR
    CLI --> READ
    CLI --> ASSEMBLE
    CLI --> EXPORT
    CLI --> MOD
    EXTR --> IR
    EXTR --> RULES
    EXTR --> MOD
    EXTR --> UTIL
    READ --> IR
    READ --> MOD
    RULES --> MOD
    ASSEMBLE --> IR
    ASSEMBLE --> MOD
    EXPORT --> MOD
    IR --> MOD

    LIBS{{"PyMuPDF, PaddleOCR, pandoc,<br/>lxml, cairosvg"}}
    READ -.->|"за интерфейсом"| LIBS
    EXTR -.->|"за интерфейсом"| LIBS

    classDef pure fill:#E1F5EE,stroke:#0F6E56,color:#04342C
    classDef ext fill:#FAEEDA,stroke:#854F0B,color:#412402
    class MOD,IR pure
    class LIBS ext
```

Зачем так:
- `models/` и `ir.py` ничего не импортируют из тяжёлого, поэтому их тестируют без моделей и PDF-библиотек.
- Тяжёлые библиотеки доступны только через интерфейсы (`BookSource`, `LayoutAdapter`, `FormulaRecognizer`). Если лицензия PyMuPDF не подойдёт, меняется один модуль.
- Сейчас есть два отступления от схемы: `rules/` импортирует `Region` из `readers/` (стрелка `rules -> readers` не нарисована; `todos.md`, п. 10), а `models/document.py` импортирует `TocNode` из `ir.py` при том, что `ir.py` импортирует `Location` из `models/`. Оба стоит развязать.

## 5. Где работают правила

Из чего складывается итоговый LaTeX и оценка. Три вида правил, у каждого свой смысл.

```mermaid
flowchart LR
    RAW["Сырой вывод модели"] --> R1

    subgraph FIX["latex_rule: меняют строку"]
        R1["strip_math_delimiters"] --> R2["strip_tag"] --> R3["collapse_whitespace"]
    end

    R3 --> OUT["latex"]
    OUT --> K1

    subgraph CHK["latex_check: только помечают"]
        K1["empty"] --- K2["unbalanced_braces,<br/>unbalanced_left_right"] --- K3["repetition_loop,<br/>too_long"]
    end

    K3 --> CONF["confidence = 1 - 0.35 x число проблем<br/>(empty => 0.0)"]
    CONF --> REV{"Есть проблемы?"}
    REV -- да --> NR["needs_review, попадает в review.md"]
    REV -- нет --> OK["принимаем"]

    R1 -.-> LOG
    R2 -.-> LOG
    R3 -.-> LOG["RuleHit: что и где изменено"]

    REGR["region_rule<br/>до распознавания"] -.-> LOG

    classDef ready fill:#E1F5EE,stroke:#0F6E56,color:#04342C
    classDef warn fill:#FAEEDA,stroke:#854F0B,color:#412402
    class R1,R2,R3,K1,K2,K3,CONF,LOG,REGR ready
    class NR warn
```

Зачем так:
- Правила, которые меняют текст, отделены от проверок, которые его только оценивают: ошибочная замена тихо портит результат, а проверка максимум ошибочно пометит формулу.
- Модель не отдаёт уверенность, поэтому её заменяют проверки. Оценка грубая и нужна для очереди на ревью, не для статистики.
- Лог `RuleHit` позволяет понять, какое правило испортило конкретную формулу, и измерить пользу каждого правила на golden corpus.

Правила над регионами (`rules/regions.py`): `drop_low_confidence`, `drop_degenerate`, `drop_inline_formulas`, `drop_formulas_in_header_footer`. Их можно отключать по имени через `default_rules(disabled=[...])`; одноимённое правило заменяет ранее зарегистрированное.
