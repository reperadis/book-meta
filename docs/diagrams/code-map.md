# Карта кода book-meta

> **Исторический snapshot.** Этот документ не регенерировался после последних изменений и может противоречить текущим `Formula`, pipeline и доменной схеме. Канонические контракты находятся в `docs/specification.md`, `docs/architecture.md` и `docs/domain-model.md`; фактический API проверяйте по исходному коду.

Все классы и функции рабочего кода пакета `book_meta` и вспомогательного `scripts/model_demo.py` — 164 узла (тесты не включены). Описания взяты из docstring'ов; связи показывают, кто кого вызывает, создаёт или реализует. Канонические стадии и инварианты — в [`../architecture.md`](../architecture.md).

## Легенда

| Элемент | Значение |
|---|---|
| Сплошная стрелка | вызов, создание или передача данных |
| Пунктирная стрелка | реализация интерфейса, возврат, вложенность или TODO |
| Прямоугольник | класс, структура, dataclass или pydantic-модель |
| Стадион | функция или метод |
| Шестиугольник | enum |
| Двойной прямоугольник | Protocol |
| Пунктирная рамка | внешний узел, описанный в другой диаграмме |
| Жёлтая заливка | заглушка или TODO |
| Голубая заливка | стадия или константа (псевдоузел для читаемости) |

Методы показаны внутри класса; свойства (`Rect.cx`, `PaddleLayout.renderer` и т.п.) не имеют скобок. Диаграммы разбиты по слоям, чтобы не превращаться в одну нечитаемую схему; узел, описанный в другом слое, повторяется как внешний (пунктирная рамка). Масштаб увеличен (`fontSize: 20px`, натуральная ширина SVG), поэтому на узком экране может понадобиться горизонтальная прокрутка или зум.

## 1. Поток выполнения: CLI → pipeline → export

Точка входа `main()` собирает `Config`, запускает `run()` и пишет артефакты. `run()` проходит стадии open → read → extract → assemble; `build()` — тонкая обёртка, если нужен только `BookDocument`. Пунктир — возврат/реализация, сплошная стрелка — вызов.

```mermaid
%%{init: {"themeVariables": {"fontSize": "20px", "fontFamily": "system-ui, sans-serif"}, "themeCSS": ".nodeLabel, .edgeLabel, .cluster-label { font-size: 20px; }", "flowchart": {"nodeSpacing": 100, "rankSpacing": 150, "padding": 24, "wrappingWidth": 480, "htmlLabels": true, "useMaxWidth": false}}}%%
flowchart TB
  subgraph G_pipeline_cfg["config.py"]
    direction TB
    n_cfg__Config["Config<br/>Настройки одного прогона: то, что пришло из CLI, передаётся через все стадии (architecture §4). Меняя layout/formula_recognizer/renderer, можно заменять тяжёлые зависимости, не трогая pipeline; pages ограничивает чтение и распознавание частью книги."]
  end
  subgraph G_pipeline_cli["cli.py"]
    direction TB
    n_cli___parser(["_parser()<br/>Собрать парсер аргументов командной строки."])
    n_cli__main(["main()<br/>Точка входа CLI: разобрать аргументы, прогнать pipeline и записать артефакты. Возвращает код выхода (0 — успех, 2 — известная ошибка конфигурации/зависимостей)."])
  end
  subgraph G_pipeline_pipe["pipeline.py"]
    direction TB
    n_pipe__BuildResult["BuildResult<br/>Результат прогона: ir (evidence источника) и doc (итоговый документ метаданных)."]
    n_pipe__run(["run()<br/>Полный конвейер open -&gt; read -&gt; extract -&gt; assemble (architecture §4, §6). Создаёт источник под нужный формат, читает BookIR, прогоняет extractors и собирает BookDocument; возвращает и IR, и документ — CLI экспортирует оба."])
    n_pipe__build(["build()<br/>Упрощённый вход конвейера: вернуть только BookDocument, без IR (удобно внешним вызовам)."])
  end
  subgraph G_pipeline_asm["assemble.py"]
    direction TB
    n_asm__assemble(["assemble()<br/>Стадия assemble: собрать BookIR и результаты extract в BookDocument (architecture §4). Распознавания здесь нет — только раскладка по полям, счётчики и предупреждения. book_id стабилен и берётся из sha256 файла, чтобы экспорты одной книги были связаны."])
  end
  subgraph G_pipeline_exp_bib["exporters/bibtex.py"]
    direction TB
    n_exp_bib__write_bibtex(["write_bibtex()<br/>Экспортировать BookDocument.bibliography в BibTeX; пока заглушка."]):::todo
  end
  subgraph G_pipeline_exp_json["exporters/json.py"]
    direction TB
    n_exp_json__write_book_json(["write_book_json()<br/>Стадия export: записать итоговый BookDocument в &lt;out_dir&gt;/book.json и вернуть путь."])
    n_exp_json__write_ir_json(["write_ir_json()<br/>Отладочный экспорт: записать BookIR (блоки и evidence) в &lt;out_dir&gt;/ir.json."])
  end
  subgraph G_pipeline_exp_review["exporters/review.py"]
    direction TB
    n_exp_review__write_review(["write_review()<br/>Собрать review.md по элементам с needs_review; пока заглушка (architecture §3.3)."]):::todo
  end
  subgraph G_pipeline_ext["Внешние связи и константы"]
    direction TB
    x_pipeline_stage_open(["open_book()<br/>создаёт BookSource"]):::pseudo
    x_pipeline_stage_read(["source.read_ir()<br/>создаёт BookIR"]):::pseudo
    x_pipeline_stage_extract(["extract_all()<br/>создаёт Extracted"]):::pseudo
    n_bib__BibRecord["BibRecord<br/>Итоговая библиографическая запись книги. Собирается из метаданных контейнера, структурного оглавления, текстовых блоков (титул, колофон) и layout-регионов; prov фиксирует, какой источник победил (architecture §5.2)."]:::external
    n_doc__BookDocument["BookDocument<br/>То, что мы заключили о книге: оглавление, библиография, формулы, рисунки и ссылки. Metadata-first: основной текст книги сюда не входит — он остаётся в BookIR как evidence. Каждый доменный объект несёт Provenance, поэтому результат можно проверить и отправить на ревью."]:::external
    n_extr__Extracted["Extracted<br/>Промежуточный контейнер стадии extract до сборки в BookDocument (architecture §4). Сюда складываются доменные объекты от всех extractors; assemble только раскладывает их по полям документа и не выполняет распознавание."]:::external
    n_ing__source_info(["source_info()<br/>BookDocument.source: {'file', 'sha256', 'format', 'size'}."]):::external
    n_ir__BlockKind{{"BlockKind (enum)<br/>Вид блока в порядке чтения. MATH, IMAGE и TABLE — заготовки для распознавания (architecture §5)."}}:::external
    n_ir__BookIR["BookIR<br/>Точное представление источника: блоки, порядок чтения, оглавление и метаданные контейнера. Строится стадией read и служит evidence для распознавания (architecture §3.1). Может быть большим и некрасивым: raw каждого блока хранит достаточно данных, чтобы повторить шаг распознавания, не перечитывая файл."]:::external
    n_paddle__PaddleSettings["PaddleSettings<br/>Параметры моделей PaddleOCR: устройство, потоки, имена моделей, DPI и размер батча. Layout и распознавание формул берут отсюда все настройки, поэтому прогон воспроизводим и не зависит от настроек конкретного модуля."]:::external
    n_readers__get_layout(["get_layout()<br/>Создать LayoutAdapter по имени (пока только 'paddle'); тяжёлый импорт — ленивый."]):::external
    n_render__get_renderer(["get_renderer()<br/>Выбрать бэкенд растеризации: auto перебирает PyMuPDF и pypdfium2, явное имя — конкретный."]):::external
  end

  n_cli__main --> n_cli___parser
  n_cli__main --> n_cfg__Config
  n_cli__main --> n_pipe__run
  n_cli__main --> n_exp_json__write_book_json
  n_cli__main --> n_exp_json__write_ir_json
  n_cfg__Config -->|"использует"| n_paddle__PaddleSettings
  n_pipe__run --> n_ing__source_info
  n_pipe__run --> n_render__get_renderer
  n_pipe__run --> n_readers__get_layout
  n_pipe__run --> n_cfg__Config
  n_pipe__run --> x_pipeline_stage_open
  x_pipeline_stage_open -->|"read_ir()"| x_pipeline_stage_read
  x_pipeline_stage_read -->|"extract_all()"| x_pipeline_stage_extract
  x_pipeline_stage_extract --> n_asm__assemble
  n_pipe__run --> n_asm__assemble
  n_pipe__run -.->|"возвращает"| n_pipe__BuildResult
  n_pipe__build --> n_pipe__run
  n_asm__assemble -->|"создаёт"| n_doc__BookDocument
  n_asm__assemble --> n_bib__BibRecord
  n_asm__assemble --> n_extr__Extracted
  n_asm__assemble --> n_ir__BlockKind
  n_exp_json__write_book_json --> n_doc__BookDocument
  n_exp_json__write_ir_json --> n_ir__BookIR
  n_exp_bib__write_bibtex --> n_doc__BookDocument
  n_exp_review__write_review --> n_doc__BookDocument

  classDef external stroke-dasharray: 4 3,fill:#f4f4f4,color:#555
  classDef todo fill:#fbf3df,stroke:#9a7b3f,stroke-dasharray: 3 3
  classDef pseudo fill:#eef4fb,stroke:#5b7fa6,stroke-dasharray: 2 2
```

## 2. Данные: BookIR, BookDocument и доменные модели

Структуры и их связи. `BookIR` — evidence источника; `BookDocument` — итог. Доменные объекты (`Formula`, `Figure`) не входят в `Block`, а ссылаются на него через `Location`.

```mermaid
%%{init: {"themeVariables": {"fontSize": "20px", "fontFamily": "system-ui, sans-serif"}, "themeCSS": ".nodeLabel, .edgeLabel, .cluster-label { font-size: 20px; }", "flowchart": {"nodeSpacing": 100, "rankSpacing": 150, "padding": 24, "wrappingWidth": 480, "htmlLabels": true, "useMaxWidth": false}}}%%
flowchart TB
  subgraph G_data_ir["ir.py"]
    direction TB
    n_ir__BlockKind{{"BlockKind (enum)<br/>Вид блока в порядке чтения. MATH, IMAGE и TABLE — заготовки для распознавания (architecture §5)."}}
    n_ir__Block["Block<br/>Одна единица порядка чтения плюс evidence, нужное, чтобы интерпретировать её позже (architecture §5). Блок — ещё не доменный объект: Formula/Figure создаются extractor-ами и ссылаются на блок через Location. Поэтому здесь нет готовой семантики: raw хранит MathML, xref, svg, DOM-путь и т.п."]
    n_ir__TocNode["TocNode<br/>Узел иерархического оглавления (EPUB nav/NCX, закладки PDF, страницы оглавления)."]
    n_ir__BookIR["BookIR<br/>Точное представление источника: блоки, порядок чтения, оглавление и метаданные контейнера. Строится стадией read и служит evidence для распознавания (architecture §3.1). Может быть большим и некрасивым: raw каждого блока хранит достаточно данных, чтобы повторить шаг распознавания, не перечитывая файл."]
  end
  subgraph G_data_loc["models/location.py"]
    direction TB
    subgraph SG_n_loc__Rect["Rect"]
      direction TB
      n_loc__Rect["Rect<br/>Нормированные координаты 0..1, начало - левый верхний угол страницы."]
      n_loc__Rect_cx(["Rect.cx<br/>X-координата центра прямоугольника."])
      n_loc__Rect_cy(["Rect.cy<br/>Y-координата центра прямоугольника."])
      n_loc__Rect_w(["Rect.w<br/>Ширина прямоугольника."])
      n_loc__Rect_h(["Rect.h<br/>Высота прямоугольника."])
    end
    n_loc__Zone{{"Zone (enum)<br/>Девять зон страницы (3x3) плюс FULL_PAGE; используется для геометрических эвристик."}}
    n_loc__zone_of(["zone_of()<br/>Отнести bbox к зоне страницы: широкая и высокая рамка — FULL_PAGE, иначе ячейка сетки 3x3."])
    n_loc__PageAnchor["PageAnchor<br/>Привязка к странице (PDF и EPUB с page-list): физический индекс, печатный номер, bbox и зона."]
    n_loc__FlowAnchor["FlowAnchor<br/>Привязка к потоку EPUB, когда страниц нет: spine, href, DOM-путь и позиция в тексте."]
    n_loc__Location["Location<br/>Где элемент находится в книге: блок IR, глава, страница или поток EPUB. Extractors создают Formula/Figure с такой ссылкой вместо копирования evidence: по block_idx всегда можно вернуться к блоку, bbox и raw в BookIR (architecture §3.1)."]
  end
  subgraph G_data_prov["models/provenance.py"]
    direction TB
    n_prov__Provenance["Provenance<br/>Паспорт результата распознавания. Нужен, чтобы отличить детерминированный источник от модельного, показать уверенность и отправить сомнительные значения на ревью (needs_review), не теряя их."]
  end
  subgraph G_data_form["models/formula.py"]
    direction TB
    n_form__FormulaSource{{"FormulaSource (enum)<br/>Откуда получен LaTeX; чем дешевле источник, тем выше доверие (architecture §3.3)."}}
    n_form__Formula["Formula<br/>Итог распознавания одного блока MATH. Формула создаётся extractor-ом и ссылается на блок через Location, а не хранится внутри блока: блок остаётся evidence (bbox, MathML, кроп), формула — субъективным результатом с Provenance."]
  end
  subgraph G_data_fig["models/figure.py"]
    direction TB
    n_fig__FigureKind{{"FigureKind (enum)<br/>Тип рисунка: растровый, векторный или смешанный."}}
    n_fig__FigureAssets["FigureAssets<br/>Ссылки на файлы рисунка; preview_png есть всегда — по нему удобно смотреть и ревьюить."]
    n_fig__Figure["Figure<br/>Извлечённый рисунок: подпись, номер, ассеты и место в книге. Создаётся extractor-ом рисунков, который получает evidence из BlockKind.IMAGE/VECTOR и байты через BookSource.asset (architecture §4, §6)."]
  end
  subgraph G_data_bib["models/bibliography.py"]
    direction TB
    n_bib__Person["Person<br/>Участник издания: автор, редактор, переводчик или составитель."]
    n_bib__FieldCandidate["FieldCandidate<br/>Один найденный вариант значения поля вместе с provenance. Нужен, когда источники расходятся (контейнер, текст, layout): победитель попадает в поле записи, а все варианты остаются в BibRecord.candidates для ревью (architecture §5.2)."]
    n_bib__BookIdentifiers["BookIdentifiers<br/>Нормализованные идентификаторы книги (ISBN/ISSN/DOI, УДК/ББК и библиотечные классификации)."]
    n_bib__BibRecord["BibRecord<br/>Итоговая библиографическая запись книги. Собирается из метаданных контейнера, структурного оглавления, текстовых блоков (титул, колофон) и layout-регионов; prov фиксирует, какой источник победил (architecture §5.2)."]
    n_bib__BookReference["BookReference<br/>Библиографическая ссылка внутри книги: сырой текст, разобранные поля и место (architecture §5.1)."]
  end
  subgraph G_data_doc["models/document.py"]
    direction TB
    n_doc__BookDocument["BookDocument<br/>То, что мы заключили о книге: оглавление, библиография, формулы, рисунки и ссылки. Metadata-first: основной текст книги сюда не входит — он остаётся в BookIR как evidence. Каждый доменный объект несёт Provenance, поэтому результат можно проверить и отправить на ревью."]
  end
  subgraph G_data_extr["models/extracted.py"]
    direction TB
    n_extr__Extracted["Extracted<br/>Промежуточный контейнер стадии extract до сборки в BookDocument (architecture §4). Сюда складываются доменные объекты от всех extractors; assemble только раскладывает их по полям документа и не выполняет распознавание."]
  end

  n_ir__BookIR -->|"blocks"| n_ir__Block
  n_ir__BookIR -->|"toc"| n_ir__TocNode
  n_ir__Block --> n_ir__BlockKind
  n_ir__Block --> n_loc__Location
  n_loc__Location --> n_loc__PageAnchor
  n_loc__Location --> n_loc__FlowAnchor
  n_loc__PageAnchor --> n_loc__Rect
  n_loc__PageAnchor --> n_loc__Zone
  n_loc__zone_of --> n_loc__Rect
  n_loc__zone_of --> n_loc__Zone
  n_doc__BookDocument --> n_bib__BibRecord
  n_doc__BookDocument --> n_form__Formula
  n_doc__BookDocument --> n_fig__Figure
  n_doc__BookDocument --> n_bib__BookReference
  n_doc__BookDocument --> n_ir__TocNode
  n_bib__BibRecord --> n_bib__Person
  n_bib__BibRecord --> n_bib__FieldCandidate
  n_bib__BibRecord --> n_bib__BookIdentifiers
  n_bib__BibRecord --> n_loc__Location
  n_bib__BibRecord --> n_prov__Provenance
  n_bib__FieldCandidate --> n_prov__Provenance
  n_bib__BookReference --> n_loc__Location
  n_form__Formula --> n_form__FormulaSource
  n_form__Formula --> n_loc__Location
  n_form__Formula --> n_prov__Provenance
  n_fig__Figure --> n_fig__FigureKind
  n_fig__Figure --> n_fig__FigureAssets
  n_fig__Figure --> n_loc__Location
  n_fig__Figure --> n_prov__Provenance
  n_extr__Extracted --> n_form__Formula
  n_ir__TocNode -.->|"children"| n_ir__TocNode

  classDef external stroke-dasharray: 4 3,fill:#f4f4f4,color:#555
  classDef todo fill:#fbf3df,stroke:#9a7b3f,stroke-dasharray: 3 3
  classDef pseudo fill:#eef4fb,stroke:#5b7fa6,stroke-dasharray: 2 2
```

## 3. open / read: источники, layout и растеризация

`open_book()` выбирает формат и создаёт `BookSource`. PDF-источник сам вызывает layout (detection) и складывает регионы в `BookIR`; `PaddleLayout` — реализация `LayoutAdapter` поверх PP-DocLayout. Внешние узлы с пунктирной рамкой описаны в других диаграммах.

```mermaid
%%{init: {"themeVariables": {"fontSize": "20px", "fontFamily": "system-ui, sans-serif"}, "themeCSS": ".nodeLabel, .edgeLabel, .cluster-label { font-size: 20px; }", "flowchart": {"nodeSpacing": 100, "rankSpacing": 150, "padding": 24, "wrappingWidth": 480, "htmlLabels": true, "useMaxWidth": false}}}%%
flowchart TB
  subgraph G_readers_ing["ingest.py"]
    direction TB
    n_ing__detect_format(["detect_format()<br/>Определить формат книги по расширению; вернуть 'pdf' / 'epub' / 'djvu'."])
    n_ing__source_info(["source_info()<br/>BookDocument.source: {'file', 'sha256', 'format', 'size'}."])
  end
  subgraph G_readers_readers["readers/__init__.py"]
    direction TB
    n_readers__get_layout(["get_layout()<br/>Создать LayoutAdapter по имени (пока только 'paddle'); тяжёлый импорт — ленивый."])
    n_readers__open_book(["open_book()<br/>Стадия open: определить формат и вернуть BookSource для PDF, EPUB или DjVu (architecture §4). layout, renderer и pages можно передать снаружи, чтобы переиспользовать уже созданные объекты и ограничить набор страниц; иначе источник создаст зависимости сам."])
  end
  subgraph G_readers_rsrc["readers/base.py"]
    direction TB
    subgraph SG_n_rsrc__BookSource["BookSource"]
      direction TB
      n_rsrc__BookSource[["BookSource (protocol)<br/>Контракт источника книги, который видят pipeline и extractors (architecture §6). read_ir — стадия read; render и asset дают extractors доступ к evidence (кроп страницы, байты ассета), чтобы они не зависели от пути к файлу и формата."]]
      n_rsrc__BookSource_read_ir(["BookSource.read_ir()<br/>Прочитать файл в BookIR: блоки, порядок чтения, оглавление и метаданные контейнера."])
      n_rsrc__BookSource_render(["BookSource.render()<br/>Отрендерить часть страницы (PDF/DjVu) — источник кропов для распознавания формул и рисунков."])
      n_rsrc__BookSource_asset(["BookSource.asset()<br/>Отдать ассет по ссылке: изображение из архива EPUB или страницу/картинку DjVu."])
    end
  end
  subgraph G_readers_pdf["readers/pdf.py"]
    direction TB
    n_pdf___pymupdf(["_pymupdf()<br/>Импортировать PyMuPDF: новый пакет называется pymupdf, старый — fitz."])
    subgraph SG_n_pdf__PdfSource["PdfSource"]
      direction TB
      n_pdf__PdfSource["PdfSource<br/>BookSource для PDF: layout-регионы + текстовый слой -&gt; BookIR (architecture §4.1). Layout-модель выполняет detection, PyMuPDF — извлечение текста. Каждый регион становится блоком, а render отдаёт его кроп extractor-ам."]
      n_pdf__PdfSource___init__(["PdfSource.__init__()<br/>pages — спецификация из CLI ('5-9', с единицы); None — вся книга."])
      n_pdf__PdfSource_read_ir(["PdfSource.read_ir()<br/>Стадия read для PDF: регионы layout + текст внутри каждого -&gt; блоки BookIR. Layout вызывается один раз, регион сохраняется в block.raw['region']; для MATH текст слоя кладётся в raw['text_layer'], чтобы каскад мог попробовать дешёвую ветку."])
      n_pdf__PdfSource_read_ir_add(["PdfSource.read_ir.add()<br/>Добавить блок в IR: посчитать order для вида, зону, прогресс и индекс в списке."])
      n_pdf__PdfSource_render(["PdfSource.render()<br/>Отрендерить страницу целиком и вырезать bbox — кроп для моделей распознавания."])
      n_pdf__PdfSource_asset(["PdfSource.asset()<br/>Ассет PDF (растровый рисунок, векторная группа) — пока не реализовано."]):::todo
    end
  end
  subgraph G_readers_epub["readers/epub.py"]
    direction TB
    subgraph SG_n_epub__EpubSource["EpubSource"]
      direction TB
      n_epub__EpubSource["EpubSource<br/>Заглушка BookSource для EPUB (architecture §4.1). В будущем: DOM -&gt; блоки, MathML/TeX-аннотации в raw, assets из zip; render для EPUB не нужен."]:::todo
      n_epub__EpubSource___init__(["EpubSource.__init__()<br/>Запомнить путь; остальные аргументы (layout, renderer, pages) EPUB не использует."]):::todo
      n_epub__EpubSource_read_ir(["EpubSource.read_ir()<br/>Прочитать EPUB в BookIR — пока не реализовано."]):::todo
      n_epub__EpubSource_render(["EpubSource.render()<br/>Для EPUB не нужен: страниц как в PDF нет — пока не реализовано."]):::todo
      n_epub__EpubSource_asset(["EpubSource.asset()<br/>Отдать файл из zip EPUB (изображение, SVG) — пока не реализовано."]):::todo
    end
  end
  subgraph G_readers_djvu["readers/djvu.py"]
    direction TB
    subgraph SG_n_djvu__DjvuSource["DjvuSource"]
      direction TB
      n_djvu__DjvuSource["DjvuSource<br/>Заглушка BookSource для DjVu (architecture §4.1). В будущем: скрытый текстовый слой + outline -&gt; BookIR; без текста это скан, дальше layout/OCR по рендеру страницы. asset отдаёт страницу или вложенное изображение."]:::todo
      n_djvu__DjvuSource___init__(["DjvuSource.__init__()<br/>Запомнить путь; остальные аргументы (layout, renderer, pages) пока игнорируются."]):::todo
      n_djvu__DjvuSource_read_ir(["DjvuSource.read_ir()<br/>Прочитать DjVu в BookIR — пока не реализовано."]):::todo
      n_djvu__DjvuSource_render(["DjvuSource.render()<br/>Отрендерить часть растровой страницы DjVu — пока не реализовано."]):::todo
      n_djvu__DjvuSource_asset(["DjvuSource.asset()<br/>Отдать страницу или вложенное изображение DjVu — пока не реализовано."]):::todo
    end
  end
  subgraph G_readers_lay["readers/layout_base.py"]
    direction TB
    n_lay__RegionKind{{"RegionKind (enum)<br/>Наш словарь видов регионов; layout-метки модели переводятся в него (см. layout_paddle.LABEL_MAP)."}}
    n_lay__Region["Region<br/>Регион разметки страницы от LayoutAdapter: вид, bbox 0..1 и уверенность модели. Это результат detection, а не recognition: регион лишь говорит «здесь формула/таблица/текст». Reader превращает регионы в блоки, а правила могут их отфильтровать до распознавания."]
    subgraph SG_n_lay__LayoutAdapter["LayoutAdapter"]
      direction TB
      n_lay__LayoutAdapter[["LayoutAdapter (protocol)<br/>Контракт detection: PDF -&gt; регионы страниц (architecture §3.2). Реализации скрывают конкретную layout-модель; pages позволяет обработать только часть книги."]]
      n_lay__LayoutAdapter_regions(["LayoutAdapter.regions()<br/>Вернуть регионы выбранных страниц (None — все) в координатах 0..1."])
    end
  end
  subgraph G_readers_lay_paddle["readers/layout_paddle.py"]
    direction TB
    n_lay_paddle__map_label(["map_label()<br/>Перевести метку PP-DocLayout в RegionKind; неизвестные метки становятся OTHER."])
    n_lay_paddle___clamp(["_clamp()<br/>Ограничить координату диапазоном 0..1 (модель иногда выходит за границы страницы)."])
    subgraph SG_n_lay_paddle__PaddleLayout["PaddleLayout"]
      direction TB
      n_lay_paddle__PaddleLayout["PaddleLayout<br/>LayoutAdapter на PP-DocLayout (PaddleOCR 3.x): растеризует страницы и возвращает регионы. Модель работает на CPU; тяжёлый импорт PaddleOCR откладывается до первого detector."]
      n_lay_paddle__PaddleLayout___init__(["PaddleLayout.__init__()<br/>detector можно подставить заглушкой в тестах, чтобы не загружать модель."])
      n_lay_paddle__PaddleLayout_renderer(["PaddleLayout.renderer<br/>Растеризатор страниц; создаётся лениво при первом обращении."])
      n_lay_paddle__PaddleLayout_detector(["PaddleLayout.detector<br/>Модель PP-DocLayout; создаётся лениво, чтобы не импортировать PaddleOCR без надобности."])
      n_lay_paddle__PaddleLayout_detect_image(["PaddleLayout.detect_image()<br/>Одна страница (уже растеризованная) -&gt; регионы в порядке сверху вниз, слева направо."])
      n_lay_paddle__PaddleLayout_regions(["PaddleLayout.regions()<br/>Все выбранные страницы PDF -&gt; плоский список регионов (detection, без recognition)."])
    end
  end
  subgraph G_readers_ext["Внешние связи и константы"]
    direction TB
    x_readers_LABEL_MAP["LABEL_MAP<br/>метки PP-DocLayout → RegionKind"]:::pseudo
    n_ir__Block["Block<br/>Одна единица порядка чтения плюс evidence, нужное, чтобы интерпретировать её позже (architecture §5). Блок — ещё не доменный объект: Formula/Figure создаются extractor-ами и ссылаются на блок через Location. Поэтому здесь нет готовой семантики: raw хранит MathML, xref, svg, DOM-путь и т.п."]:::external
    n_ir__BookIR["BookIR<br/>Точное представление источника: блоки, порядок чтения, оглавление и метаданные контейнера. Строится стадией read и служит evidence для распознавания (architecture §3.1). Может быть большим и некрасивым: raw каждого блока хранит достаточно данных, чтобы повторить шаг распознавания, не перечитывая файл."]:::external
    n_loc__Location["Location<br/>Где элемент находится в книге: блок IR, глава, страница или поток EPUB. Extractors создают Formula/Figure с такой ссылкой вместо копирования evidence: по block_idx всегда можно вернуться к блоку, bbox и raw в BookIR (architecture §3.1)."]:::external
    n_loc__PageAnchor["PageAnchor<br/>Привязка к странице (PDF и EPUB с page-list): физический индекс, печатный номер, bbox и зона."]:::external
    n_loc__Rect["Rect<br/>Нормированные координаты 0..1, начало - левый верхний угол страницы."]:::external
    n_loc__zone_of(["zone_of()<br/>Отнести bbox к зоне страницы: широкая и высокая рамка — FULL_PAGE, иначе ячейка сетки 3x3."]):::external
    n_paddle__PaddleSettings["PaddleSettings<br/>Параметры моделей PaddleOCR: устройство, потоки, имена моделей, DPI и размер батча. Layout и распознавание формул берут отсюда все настройки, поэтому прогон воспроизводим и не зависит от настроек конкретного модуля."]:::external
    n_paddle__common_kwargs(["common_kwargs()<br/>Аргументы, общие для всех модулей PaddleOCR 3.x."]):::external
    n_paddle__import_paddleocr(["import_paddleocr()<br/>Лениво импортировать PaddleOCR; если пакета нет — понятная ModelDependencyError."]):::external
    n_paddle__pil_to_bgr(["pil_to_bgr()<br/>PIL.Image -&gt; numpy BGR (PaddleOCR ожидает BGR)."]):::external
    n_paddle__result_data(["result_data()<br/>Результат модуля PaddleOCR -&gt; внутренний словарь (формат слегка отличается между версиями)."]):::external
    n_pages__parse_page_spec(["parse_page_spec()<br/>'3', '5-9', '1,4,7-8' (с единицы) -&gt; отсортированные индексы с нуля. None -&gt; все страницы."]):::external
    n_render__PageRenderer_page_count(["PageRenderer.page_count()<br/>Сколько страниц в PDF."]):::external
    n_render__PageRenderer_render_page(["PageRenderer.render_page()<br/>Отрендерить страницу с нуля в RGB с заданным DPI."]):::external
    n_render__get_renderer(["get_renderer()<br/>Выбрать бэкенд растеризации: auto перебирает PyMuPDF и pypdfium2, явное имя — конкретный."]):::external
  end

  n_ing__source_info --> n_ing__detect_format
  n_readers__open_book --> n_ing__detect_format
  n_readers__open_book --> n_readers__get_layout
  n_readers__open_book -->|"создаёт"| n_pdf__PdfSource
  n_readers__open_book --> n_epub__EpubSource
  n_readers__open_book --> n_djvu__DjvuSource
  n_readers__open_book --> n_render__get_renderer
  n_readers__get_layout -->|"создаёт"| n_lay_paddle__PaddleLayout
  n_pdf__PdfSource -.->|"реализует"| n_rsrc__BookSource
  n_epub__EpubSource -.->|"реализует"| n_rsrc__BookSource
  n_djvu__DjvuSource -.->|"реализует"| n_rsrc__BookSource
  n_lay_paddle__PaddleLayout -.->|"реализует"| n_lay__LayoutAdapter
  n_pdf__PdfSource_read_ir --> n_pdf___pymupdf
  n_pdf__PdfSource_read_ir --> n_pages__parse_page_spec
  n_pdf__PdfSource_read_ir -->|"layout.regions()"| n_lay__LayoutAdapter_regions
  n_pdf__PdfSource_read_ir --> n_loc__zone_of
  n_pdf__PdfSource_read_ir --> n_pdf__PdfSource_read_ir_add
  n_pdf__PdfSource_read_ir -.->|"создаёт"| n_ir__BookIR
  n_pdf__PdfSource_read_ir --> n_ir__Block
  n_pdf__PdfSource_read_ir --> n_loc__Location
  n_pdf__PdfSource_read_ir --> n_loc__PageAnchor
  n_pdf__PdfSource_render --> n_render__PageRenderer_render_page
  n_lay_paddle__PaddleLayout_regions --> n_lay_paddle__PaddleLayout_renderer
  n_lay_paddle__PaddleLayout_regions --> n_lay_paddle__PaddleLayout_detect_image
  n_lay_paddle__PaddleLayout_regions --> n_render__PageRenderer_page_count
  n_lay_paddle__PaddleLayout_regions --> n_render__PageRenderer_render_page
  n_lay_paddle__PaddleLayout_renderer --> n_render__get_renderer
  n_lay_paddle__PaddleLayout_detector --> n_paddle__import_paddleocr
  n_lay_paddle__PaddleLayout_detector --> n_paddle__common_kwargs
  n_lay_paddle__PaddleLayout_detector --> n_paddle__PaddleSettings
  n_lay_paddle__PaddleLayout_detect_image --> n_lay_paddle__PaddleLayout_detector
  n_lay_paddle__PaddleLayout_detect_image --> n_paddle__pil_to_bgr
  n_lay_paddle__PaddleLayout_detect_image --> n_paddle__result_data
  n_lay_paddle__PaddleLayout_detect_image --> n_lay_paddle__map_label
  n_lay_paddle__PaddleLayout_detect_image --> n_lay_paddle___clamp
  n_lay_paddle__PaddleLayout_detect_image --> n_lay__Region
  n_lay_paddle__PaddleLayout_detect_image --> n_loc__Rect
  n_lay_paddle__map_label --> n_lay__RegionKind
  n_lay_paddle__map_label -.->|"читает"| x_readers_LABEL_MAP
  n_lay__LayoutAdapter_regions --> n_lay__Region
  n_lay__Region --> n_lay__RegionKind
  n_lay__Region --> n_loc__Rect
  n_lay_paddle__PaddleLayout___init__ --> n_paddle__PaddleSettings

  classDef external stroke-dasharray: 4 3,fill:#f4f4f4,color:#555
  classDef todo fill:#fbf3df,stroke:#9a7b3f,stroke-dasharray: 3 3
  classDef pseudo fill:#eef4fb,stroke:#5b7fa6,stroke-dasharray: 2 2
```

## 4. extract: каскад формул и модельный batch

`extract_all()` — стадия extract. Каскад сначала пробует дешёвые ветки (TeX → MathML → текстовый слой PDF), затем один раз запускает модель по всем оставшимся блокам `MATH`. Layout берётся из `BookIR` через `IRLayout`, правила — из `rules`.

```mermaid
%%{init: {"themeVariables": {"fontSize": "20px", "fontFamily": "system-ui, sans-serif"}, "themeCSS": ".nodeLabel, .edgeLabel, .cluster-label { font-size: 20px; }", "flowchart": {"nodeSpacing": 100, "rankSpacing": 150, "padding": 24, "wrappingWidth": 480, "htmlLabels": true, "useMaxWidth": false}}}%%
flowchart TB
  subgraph G_extract_exrun["extractors/run.py"]
    direction TB
    n_exrun__extract_all(["extract_all()<br/>Стадия extract: прогнать все распознаватели над BookIR и собрать результаты. source даёт доступ к evidence (кропы, ассеты), config — выбор моделей; файл заново не открывается, финальные экспорты здесь не формируются (architecture §4)."])
  end
  subgraph G_extract_casc["extractors/formulas/cascade.py"]
    direction TB
    n_casc__RawFormula["RawFormula<br/>LaTeX, полученный из дешёвого источника, ещё до превращения в доменную Formula."]
    n_casc__from_tex_annotation(["from_tex_annotation()<br/>Ветка 1 каскада: явная TeX-аннотация / alt / data-tex (EPUB). Самый дешёвый и надёжный источник (architecture §3.3). None — если аннотации нет."]):::todo
    n_casc__from_mathml(["from_mathml()<br/>Ветка 2 каскада: встроенный MathML -&gt; LaTeX (через pandoc), затем latex_check."]):::todo
    n_casc__from_pdf_text_layer(["from_pdf_text_layer()<br/>Ветка 3 каскада: восстановить LaTeX из текстового слоя PDF (raw['text_layer']). Работает только для born-digital страниц; затем результат проходит latex_check."]):::todo
    n_casc___bbox_key(["_bbox_key()<br/>Ключ сопоставления кандидата модели с блоком MATH: страница + bbox (с округлением)."])
    n_casc___to_formula(["_to_formula()<br/>Превратить кандидата модели в доменную Formula с Location и Provenance."])
    n_casc__extract(["extract()<br/>Извлечь все формулы книги: сначала дешёвые источники по блокам, затем один batch модели. Регионы берутся из IR, поэтому layout второй раз не запускается. Возвращает формулы в порядке блоков; кандидаты с проблемами получают needs_review (architecture §3.3, §4)."])
  end
  subgraph G_extract_imgm["extractors/formulas/image_model.py"]
    direction TB
    n_imgm__FormulaCandidate["FormulaCandidate<br/>Результат распознавания одного региона: LaTeX после правил, проверки, кроп и уверенность. Ещё не доменная Formula: здесь нет Location/Provenance — их добавляет каскад."]
    n_imgm__ModelRun["ModelRun<br/>Результат прохода по книге: формулы-кандидаты и сработавшие правила над регионами."]
    n_imgm__crop_png(["crop_png()<br/>Вырезать rect с полями pad_px и вернуть PNG-байты и размер; None — если кроп вырожденный."])
    n_imgm__recognize_formulas(["recognize_formulas()<br/>Модельная ветка каскада: регионы формул -&gt; кропы -&gt; один batch распознавателя -&gt; LaTeX. include_inline=True отключает правило drop_inline_formulas. Layout-регионы фильтруются правилами, LaTeX проходит через apply_latex и check_latex; результат — ModelRun."])
  end
  subgraph G_extract_irl["extractors/formulas/ir_layout.py"]
    direction TB
    subgraph SG_n_irl__IRLayout["IRLayout"]
      direction TB
      n_irl__IRLayout["IRLayout<br/>LayoutAdapter поверх готового BookIR: отдаёт регионы, сохранённые reader-ом. Нужен, чтобы image_model.recognize_formulas не запускал layout-модель второй раз."]
      n_irl__IRLayout___init__(["IRLayout.__init__()<br/>Собрать регионы из block.raw['region'] один раз при создании."])
      n_irl__IRLayout_regions(["IRLayout.regions()<br/>Вернуть сохранённые регионы, при необходимости только для выбранных страниц."])
    end
  end
  subgraph G_extract_mml["extractors/formulas/mathml_parser.py"]
    direction TB
    n_mml__extract_latex_from_mathml(["extract_latex_from_mathml()<br/>Извлекает готовый LaTeX из MathML. Если MathML нет или в нем нет аннотации — возвращает None. Используется каскадом (from_tex_annotation) до обращения к модели: готовый LaTeX надёжнее и не требует рендера."])
  end
  subgraph G_extract_num["extractors/formulas/numbering.py"]
    direction TB
    n_num__extract_tag_from_latex(["extract_tag_from_latex()<br/>Ищет &#92;tag{...} или &#92;tag*{...} в строке LaTeX. Возвращает кортеж: (LaTeX_без_тега, номер_или_None)"])
  end
  subgraph G_extract_rec["extractors/formulas/recognizers/__init__.py"]
    direction TB
    subgraph SG_n_rec__FormulaRecognizer["FormulaRecognizer"]
      direction TB
      n_rec__FormulaRecognizer[["FormulaRecognizer (protocol)<br/>Контракт recognition «изображение формулы -&gt; LaTeX» (architecture §3.2–3.3). Реализации взаимозаменяемы: каскад и image_model работают только через этот интерфейс."]]
      n_rec__FormulaRecognizer_recognize(["FormulaRecognizer.recognize()<br/>PNG кропа -&gt; (latex, confidence). confidence = NaN, если модель её не даёт."])
    end
    n_rec__recognize_many(["recognize_many()<br/>Пакетное распознавание, если реализация его умеет, иначе по одному."])
    n_rec__get_recognizer(["get_recognizer()<br/>Фабрика распознавателя по Config.formula_recognizer; тяжёлый импорт — ленивый."])
  end
  subgraph G_extract_rec_paddle["extractors/formulas/recognizers/paddle.py"]
    direction TB
    subgraph SG_n_rec_paddle__PaddleFormulaRecognizer["PaddleFormulaRecognizer"]
      direction TB
      n_rec_paddle__PaddleFormulaRecognizer["PaddleFormulaRecognizer<br/>FormulaRecognizer на PP-FormulaNet: батчи кропов, мелкие кропы пропускаются."]
      n_rec_paddle__PaddleFormulaRecognizer___init__(["PaddleFormulaRecognizer.__init__()<br/>model можно подставить заглушкой в тестах, чтобы не загружать PaddleOCR."])
      n_rec_paddle__PaddleFormulaRecognizer_model(["PaddleFormulaRecognizer.model<br/>Модель FormulaRecognition; создаётся лениво при первом распознавании."])
      n_rec_paddle__PaddleFormulaRecognizer_recognize(["PaddleFormulaRecognizer.recognize()<br/>Распознать один кроп; обёртка над recognize_batch."])
      n_rec_paddle__PaddleFormulaRecognizer_recognize_batch(["PaddleFormulaRecognizer.recognize_batch()<br/>Распознать пачку кропов; слишком мелкие кропы возвращают пустую строку и NaN."])
    end
  end
  subgraph G_extract_ext["Внешние связи и константы"]
    direction TB
    x_extract_cheap_sources["CHEAP_SOURCES<br/>TeX → MathML → текстовый слой PDF"]:::pseudo
    n_cfg__Config["Config<br/>Настройки одного прогона: то, что пришло из CLI, передаётся через все стадии (architecture §4). Меняя layout/formula_recognizer/renderer, можно заменять тяжёлые зависимости, не трогая pipeline; pages ограничивает чтение и распознавание частью книги."]:::external
    n_extr__Extracted["Extracted<br/>Промежуточный контейнер стадии extract до сборки в BookDocument (architecture §4). Сюда складываются доменные объекты от всех extractors; assemble только раскладывает их по полям документа и не выполняет распознавание."]:::external
    n_form__Formula["Formula<br/>Итог распознавания одного блока MATH. Формула создаётся extractor-ом и ссылается на блок через Location, а не хранится внутри блока: блок остаётся evidence (bbox, MathML, кроп), формула — субъективным результатом с Provenance."]:::external
    n_form__FormulaSource{{"FormulaSource (enum)<br/>Откуда получен LaTeX; чем дешевле источник, тем выше доверие (architecture §3.3)."}}:::external
    n_ir__Block["Block<br/>Одна единица порядка чтения плюс evidence, нужное, чтобы интерпретировать её позже (architecture §5). Блок — ещё не доменный объект: Formula/Figure создаются extractor-ами и ссылаются на блок через Location. Поэтому здесь нет готовой семантики: raw хранит MathML, xref, svg, DOM-путь и т.п."]:::external
    n_ir__BlockKind{{"BlockKind (enum)<br/>Вид блока в порядке чтения. MATH, IMAGE и TABLE — заготовки для распознавания (architecture §5)."}}:::external
    n_ir__BookIR["BookIR<br/>Точное представление источника: блоки, порядок чтения, оглавление и метаданные контейнера. Строится стадией read и служит evidence для распознавания (architecture §3.1). Может быть большим и некрасивым: raw каждого блока хранит достаточно данных, чтобы повторить шаг распознавания, не перечитывая файл."]:::external
    n_lay__LayoutAdapter[["LayoutAdapter (protocol)<br/>Контракт detection: PDF -&gt; регионы страниц (architecture §3.2). Реализации скрывают конкретную layout-модель; pages позволяет обработать только часть книги."]]:::external
    n_lay__Region["Region<br/>Регион разметки страницы от LayoutAdapter: вид, bbox 0..1 и уверенность модели. Это результат detection, а не recognition: регион лишь говорит «здесь формула/таблица/текст». Reader превращает регионы в блоки, а правила могут их отфильтровать до распознавания."]:::external
    n_loc__Location["Location<br/>Где элемент находится в книге: блок IR, глава, страница или поток EPUB. Extractors создают Formula/Figure с такой ссылкой вместо копирования evidence: по block_idx всегда можно вернуться к блоку, bbox и raw в BookIR (architecture §3.1)."]:::external
    n_loc__Rect["Rect<br/>Нормированные координаты 0..1, начало - левый верхний угол страницы."]:::external
    n_paddle__PaddleSettings["PaddleSettings<br/>Параметры моделей PaddleOCR: устройство, потоки, имена моделей, DPI и размер батча. Layout и распознавание формул берут отсюда все настройки, поэтому прогон воспроизводим и не зависит от настроек конкретного модуля."]:::external
    n_paddle__common_kwargs(["common_kwargs()<br/>Аргументы, общие для всех модулей PaddleOCR 3.x."]):::external
    n_paddle__import_paddleocr(["import_paddleocr()<br/>Лениво импортировать PaddleOCR; если пакета нет — понятная ModelDependencyError."]):::external
    n_paddle__png_to_bgr(["png_to_bgr()<br/>PNG-байты кропа -&gt; numpy BGR, как ожидает PaddleOCR."]):::external
    n_paddle__result_data(["result_data()<br/>Результат модуля PaddleOCR -&gt; внутренний словарь (формат слегка отличается между версиями)."]):::external
    n_prov__Provenance["Provenance<br/>Паспорт результата распознавания. Нужен, чтобы отличить детерминированный источник от модельного, показать уверенность и отправить сомнительные значения на ревью (needs_review), не теряя их."]:::external
    n_rb__RuleSet_apply_latex(["RuleSet.apply_latex()<br/>Применить все активные latex_rule по порядку; вернуть исправленный LaTeX и RuleHit-и."]):::external
    n_rb__RuleSet_apply_regions(["RuleSet.apply_regions()<br/>Применить все активные region_rule по порядку; вернуть итоговые регионы и RuleHit-и."]):::external
    n_rb__RuleSet_check_latex(["RuleSet.check_latex()<br/>Прогнать все проверки LaTeX; вернуть список проблем (пустой список — всё в порядке)."]):::external
    n_rb__default_rules(["default_rules()<br/>Набор со всеми зарегистрированными правилами (стартовые + ваши, если модуль с ними импортирован)."]):::external
    n_render__PageRenderer_render_page(["PageRenderer.render_page()<br/>Отрендерить страницу с нуля в RGB с заданным DPI."]):::external
    n_render__get_renderer(["get_renderer()<br/>Выбрать бэкенд растеризации: auto перебирает PyMuPDF и pypdfium2, явное имя — конкретный."]):::external
    n_rlatex__confidence_from_issues(["confidence_from_issues()<br/>Оценка уверенности по проблемам: 0 для пустого результата, иначе 1 минус штраф за каждую."]):::external
    n_rsrc__BookSource[["BookSource (protocol)<br/>Контракт источника книги, который видят pipeline и extractors (architecture §6). read_ir — стадия read; render и asset дают extractors доступ к evidence (кроп страницы, байты ассета), чтобы они не зависели от пути к файлу и формата."]]:::external
  end

  n_exrun__extract_all --> n_casc__extract
  n_exrun__extract_all -.->|"возвращает"| n_extr__Extracted
  n_casc__extract --> n_ir__BookIR
  n_casc__extract --> n_rsrc__BookSource
  n_casc__extract --> n_cfg__Config
  n_casc__extract --> n_ir__BlockKind
  n_casc__extract -.->|"перебирает"| x_extract_cheap_sources
  x_extract_cheap_sources --> n_casc__from_tex_annotation
  x_extract_cheap_sources --> n_casc__from_mathml
  x_extract_cheap_sources --> n_casc__from_pdf_text_layer
  n_casc__extract --> n_imgm__recognize_formulas
  n_casc__extract --> n_irl__IRLayout
  n_casc__extract --> n_rec__get_recognizer
  n_casc__extract --> n_render__get_renderer
  n_casc__extract --> n_casc___bbox_key
  n_casc__extract --> n_casc___to_formula
  n_casc___to_formula --> n_num__extract_tag_from_latex
  n_casc___to_formula -->|"создаёт"| n_form__Formula
  n_casc___to_formula --> n_prov__Provenance
  n_casc___to_formula --> n_form__FormulaSource
  n_casc___to_formula --> n_loc__Location
  n_casc__from_tex_annotation -.->|"TODO"| n_mml__extract_latex_from_mathml
  n_casc__from_pdf_text_layer -.->|"raw[text_layer]"| n_ir__Block
  n_imgm__recognize_formulas --> n_rb__default_rules
  n_imgm__recognize_formulas -.->|"layout"| n_irl__IRLayout
  n_imgm__recognize_formulas --> n_render__PageRenderer_render_page
  n_imgm__recognize_formulas --> n_imgm__crop_png
  n_imgm__recognize_formulas --> n_rec__recognize_many
  n_imgm__recognize_formulas --> n_rb__RuleSet_apply_regions
  n_imgm__recognize_formulas --> n_rb__RuleSet_apply_latex
  n_imgm__recognize_formulas --> n_rb__RuleSet_check_latex
  n_imgm__recognize_formulas --> n_rlatex__confidence_from_issues
  n_imgm__recognize_formulas -.->|"создаёт"| n_imgm__FormulaCandidate
  n_imgm__recognize_formulas -.->|"возвращает"| n_imgm__ModelRun
  n_imgm__recognize_formulas --> n_paddle__PaddleSettings
  n_imgm__crop_png --> n_loc__Rect
  n_imgm__FormulaCandidate --> n_loc__Rect
  n_imgm__ModelRun --> n_imgm__FormulaCandidate
  n_rec__recognize_many --> n_rec__FormulaRecognizer_recognize
  n_rec__recognize_many --> n_rec_paddle__PaddleFormulaRecognizer_recognize_batch
  n_rec__get_recognizer --> n_rec_paddle__PaddleFormulaRecognizer
  n_rec_paddle__PaddleFormulaRecognizer_recognize --> n_rec_paddle__PaddleFormulaRecognizer_recognize_batch
  n_rec_paddle__PaddleFormulaRecognizer_recognize_batch --> n_paddle__png_to_bgr
  n_rec_paddle__PaddleFormulaRecognizer_recognize_batch --> n_rec_paddle__PaddleFormulaRecognizer_model
  n_rec_paddle__PaddleFormulaRecognizer_recognize_batch --> n_paddle__result_data
  n_rec_paddle__PaddleFormulaRecognizer_model --> n_paddle__import_paddleocr
  n_rec_paddle__PaddleFormulaRecognizer_model --> n_paddle__common_kwargs
  n_rec_paddle__PaddleFormulaRecognizer_model --> n_paddle__PaddleSettings
  n_rec_paddle__PaddleFormulaRecognizer___init__ --> n_paddle__PaddleSettings
  n_irl__IRLayout -.->|"реализует"| n_lay__LayoutAdapter
  n_irl__IRLayout___init__ --> n_lay__Region
  n_irl__IRLayout_regions --> n_lay__Region

  classDef external stroke-dasharray: 4 3,fill:#f4f4f4,color:#555
  classDef todo fill:#fbf3df,stroke:#9a7b3f,stroke-dasharray: 3 3
  classDef pseudo fill:#eef4fb,stroke:#5b7fa6,stroke-dasharray: 2 2
```

## 5. rules: реестр, региональные и LaTeX-правила

`RuleSet` применяет правила по `order`, ловит ошибки и пишет `RuleHit`. `region_rule` фильтрует регионы до распознавания, `latex_rule` исправляет вывод модели, `latex_check` только оценивает. Функции правил регистрируются декораторами при импорте.

```mermaid
%%{init: {"themeVariables": {"fontSize": "20px", "fontFamily": "system-ui, sans-serif"}, "themeCSS": ".nodeLabel, .edgeLabel, .cluster-label { font-size: 20px; }", "flowchart": {"nodeSpacing": 100, "rankSpacing": 150, "padding": 24, "wrappingWidth": 480, "htmlLabels": true, "useMaxWidth": false}}}%%
flowchart TB
  subgraph G_rules_rb["rules/base.py"]
    direction TB
    n_rb__Kind{{"Kind (enum)<br/>Вид правила: трансформация регионов, трансформация LaTeX или проверка без изменений."}}
    n_rb__PageContext["PageContext<br/>Контекст страницы для region_rule: все регионы до фильтрации и их индекс."]
    n_rb__LatexContext["LatexContext<br/>Контекст одного LaTeX-кропа: размеры и исходный регион для правил, зависящих от геометрии."]
    n_rb__RuleHit["RuleHit<br/>След сработавшего правила: имя, вид, что изменилось и какие регионы убраны. Нужен для отладки («какое правило что испортило») и для отчёта о ревью."]
    n_rb___Entry["_Entry<br/>Запись реестра: имя, вид, порядок применения и сама функция правила."]
    n_rb___short(["_short()<br/>Сократить строку для RuleHit.detail, чтобы отчёт не разрастался."])
    subgraph SG_n_rb__RuleSet["RuleSet"]
      direction TB
      n_rb__RuleSet["RuleSet<br/>Упорядоченный набор правил: регистрация, отключение части и применение по order. Создаётся через default_rules(); глобальный REGISTRY хранит всё, что зарегистрировано декораторами. Ошибка правила не роняет прогон, кроме strict=True (для тестов)."]
      n_rb__RuleSet___init__(["RuleSet.__init__()<br/>disabled — имена выключенных правил, strict — пробрасывать ошибки правил (тесты)."])
      n_rb__RuleSet_add(["RuleSet.add()<br/>Зарегистрировать правило; одноимённое правило заменяется, order задаёт очерёдность."])
      n_rb__RuleSet_derive(["RuleSet.derive()<br/>Новый набор с тем же составом, но другим disabled/strict (так работает default_rules)."])
      n_rb__RuleSet_names(["RuleSet.names()<br/>Имена правил: все зарегистрированные или только активные выбранного вида."])
      n_rb__RuleSet__active(["RuleSet._active()<br/>Активные (не отключённые) правила выбранного вида, отсортированные по order."])
      n_rb__RuleSet__call(["RuleSet._call()<br/>Вызвать правило, поймав ошибку: одно сломанное правило не должно ронять прогон книги."])
      n_rb__RuleSet_apply_regions(["RuleSet.apply_regions()<br/>Применить все активные region_rule по порядку; вернуть итоговые регионы и RuleHit-и."])
      n_rb__RuleSet_apply_latex(["RuleSet.apply_latex()<br/>Применить все активные latex_rule по порядку; вернуть исправленный LaTeX и RuleHit-и."])
      n_rb__RuleSet_check_latex(["RuleSet.check_latex()<br/>Прогнать все проверки LaTeX; вернуть список проблем (пустой список — всё в порядке)."])
    end
    n_rb__region_rule(["region_rule()<br/>Декоратор: зарегистрировать правило над регионами страницы (фильтрация/изменение до распознавания)."])
    n_rb__region_rule_deco(["region_rule.deco()<br/>Зарегистрировать правило в глобальном REGISTRY и вернуть его без изменений."])
    n_rb__latex_rule(["latex_rule()<br/>Декоратор: зарегистрировать правило, исправляющее LaTeX после модели."])
    n_rb__latex_rule_deco(["latex_rule.deco()<br/>Зарегистрировать правило в глобальном REGISTRY и вернуть его без изменений."])
    n_rb__latex_check(["latex_check()<br/>Декоратор: зарегистрировать проверку LaTeX; проблема снижает confidence и ведёт на ревью."])
    n_rb__latex_check_deco(["latex_check.deco()<br/>Зарегистрировать проверку в глобальном REGISTRY и вернуть её без изменений."])
    n_rb__default_rules(["default_rules()<br/>Набор со всеми зарегистрированными правилами (стартовые + ваши, если модуль с ними импортирован)."])
  end
  subgraph G_rules_geom["rules/geom.py"]
    direction TB
    n_geom__overlap_fraction(["overlap_fraction()<br/>Какая доля площади box закрыта самым перекрывающим её прямоугольником из others."])
  end
  subgraph G_rules_rlatex["rules/latex.py"]
    direction TB
    n_rlatex__strip_math_delimiters(["strip_math_delimiters()<br/>Убрать обёртки $$…$$, &#92;[…&#92;], &#92;(…&#92;), $…$: в Formula.latex хранится чистое выражение."])
    n_rlatex__strip_tag(["strip_tag()<br/>Вырезать &#92;tag{...} из LaTeX, чтобы он не попадал в Formula.latex (номер формулы обрабатывается отдельно)."])
    n_rlatex__collapse_whitespace(["collapse_whitespace()<br/>Схлопнуть пробелы и переносы: модель часто форматирует вывод по строкам."])
    n_rlatex___count_unescaped(["_count_unescaped()<br/>Сколько раз символ встречается вне escape-последовательностей (&#92;{ не считается)."])
    n_rlatex__check_empty(["check_empty()<br/>Проверка: пустой LaTeX значит, что модель ничего не распознала."])
    n_rlatex__check_braces(["check_braces()<br/>Проверка: число { и } должно совпадать."])
    n_rlatex__check_left_right(["check_left_right()<br/>Проверка: число &#92;left и &#92;right должно совпадать."])
    n_rlatex__check_loop(["check_loop()<br/>Проверка: повторяющийся фрагмент — признак зацикливания декодера."])
    n_rlatex__check_long(["check_long()<br/>Проверка: слишком длинный LaTeX — вероятное зацикливание декодера."])
    n_rlatex__confidence_from_issues(["confidence_from_issues()<br/>Оценка уверенности по проблемам: 0 для пустого результата, иначе 1 минус штраф за каждую."])
  end
  subgraph G_rules_rreg["rules/regions.py"]
    direction TB
    n_rreg__drop_low_confidence(["drop_low_confidence()<br/>Убрать регионы формул, в которых layout-модель уверена меньше порога."])
    n_rreg__drop_degenerate(["drop_degenerate()<br/>Убрать регионы формул с мусорной (почти нулевой) площадью."])
    n_rreg__drop_inline_formulas(["drop_inline_formulas()<br/>Inline-формула лежит внутри абзаца, выключная - между абзацами. Слабое место: если модель нарисовала текстовый регион поверх выключной формулы, она будет потеряна."])
    n_rreg__drop_formulas_in_header_footer(["drop_formulas_in_header_footer()<br/>Убрать формулы, попавшие в колонтитулы: это почти всегда шум layout-модели."])
  end
  subgraph G_rules_ext["Внешние связи и константы"]
    direction TB
    x_rules_REGISTRY["REGISTRY<br/>глобальный RuleSet с зарегистрированными правилами"]:::pseudo
    x_rules_NOTE_IMPORT["import rules.latex / rules.regions<br/>декораторы заполняют REGISTRY"]:::pseudo
    x_rules_TEXT_LIKE["TEXT_LIKE<br/>регионы, где возможна inline-формула"]:::pseudo
    n_lay__Region["Region<br/>Регион разметки страницы от LayoutAdapter: вид, bbox 0..1 и уверенность модели. Это результат detection, а не recognition: регион лишь говорит «здесь формула/таблица/текст». Reader превращает регионы в блоки, а правила могут их отфильтровать до распознавания."]:::external
    n_lay__RegionKind{{"RegionKind (enum)<br/>Наш словарь видов регионов; layout-метки модели переводятся в него (см. layout_paddle.LABEL_MAP)."}}:::external
    n_loc__Rect["Rect<br/>Нормированные координаты 0..1, начало - левый верхний угол страницы."]:::external
    n_num__extract_tag_from_latex(["extract_tag_from_latex()<br/>Ищет &#92;tag{...} или &#92;tag*{...} в строке LaTeX. Возвращает кортеж: (LaTeX_без_тега, номер_или_None)"]):::external
  end

  n_rb__region_rule --> n_rb__region_rule_deco
  n_rb__latex_rule --> n_rb__latex_rule_deco
  n_rb__latex_check --> n_rb__latex_check_deco
  n_rb__region_rule_deco --> n_rb__RuleSet_add
  n_rb__latex_rule_deco --> n_rb__RuleSet_add
  n_rb__latex_check_deco --> n_rb__RuleSet_add
  x_rules_REGISTRY --> n_rb__RuleSet_add
  x_rules_REGISTRY -.->|"экземпляр"| n_rb__RuleSet
  n_rb__default_rules --> x_rules_REGISTRY
  n_rb__default_rules --> n_rb__RuleSet_derive
  n_rb__default_rules -.->|"импорт"| x_rules_NOTE_IMPORT
  n_rb__RuleSet_add --> n_rb___Entry
  n_rb__RuleSet_derive --> n_rb__RuleSet___init__
  n_rb__RuleSet_names --> n_rb__RuleSet__active
  n_rb__RuleSet_apply_regions --> n_rb__RuleSet__active
  n_rb__RuleSet_apply_regions --> n_rb__RuleSet__call
  n_rb__RuleSet_apply_latex --> n_rb__RuleSet__active
  n_rb__RuleSet_apply_latex --> n_rb__RuleSet__call
  n_rb__RuleSet_check_latex --> n_rb__RuleSet__active
  n_rb__RuleSet_check_latex --> n_rb__RuleSet__call
  n_rb__RuleSet_apply_regions -.->|"пишет"| n_rb__RuleHit
  n_rb__RuleSet_apply_latex -.->|"пишет"| n_rb__RuleHit
  n_rb__RuleSet_apply_latex --> n_rb___short
  n_rb__RuleSet__active --> n_rb__Kind
  n_rb__RuleSet_apply_regions --> n_rb__PageContext
  n_rb__RuleSet_apply_latex --> n_rb__LatexContext
  n_rb__RuleSet_check_latex --> n_rb__LatexContext
  n_rreg__drop_inline_formulas --> n_geom__overlap_fraction
  n_rreg__drop_formulas_in_header_footer --> n_geom__overlap_fraction
  n_geom__overlap_fraction --> n_loc__Rect
  n_rreg__drop_low_confidence --> n_lay__Region
  n_rreg__drop_degenerate --> n_lay__Region
  n_rreg__drop_inline_formulas --> n_lay__Region
  n_rreg__drop_formulas_in_header_footer --> n_lay__Region
  n_rreg__drop_low_confidence --> n_lay__RegionKind
  n_rreg__drop_degenerate --> n_lay__RegionKind
  n_rreg__drop_inline_formulas --> n_lay__RegionKind
  n_rreg__drop_formulas_in_header_footer --> n_lay__RegionKind
  n_rreg__drop_inline_formulas --> x_rules_TEXT_LIKE
  n_rlatex__strip_tag --> n_num__extract_tag_from_latex
  n_rlatex__check_braces --> n_rlatex___count_unescaped

  classDef external stroke-dasharray: 4 3,fill:#f4f4f4,color:#555
  classDef todo fill:#fbf3df,stroke:#9a7b3f,stroke-dasharray: 3 3
  classDef pseudo fill:#eef4fb,stroke:#5b7fa6,stroke-dasharray: 2 2
```

## 6. Настройки и утилиты: Paddle runtime, страницы, рендеринг

`PaddleSettings` — единые настройки моделей; `get_renderer()` выбирает PyMuPDF или pypdfium2 за интерфейсом `PageRenderer`; `parse_page_spec()` разбирает `--pages`.

```mermaid
%%{init: {"themeVariables": {"fontSize": "20px", "fontFamily": "system-ui, sans-serif"}, "themeCSS": ".nodeLabel, .edgeLabel, .cluster-label { font-size: 20px; }", "flowchart": {"nodeSpacing": 100, "rankSpacing": 150, "padding": 24, "wrappingWidth": 480, "htmlLabels": true, "useMaxWidth": false}}}%%
flowchart TB
  subgraph G_utils_paddle["utils/paddle_runtime.py"]
    direction TB
    n_paddle__ModelDependencyError["ModelDependencyError (exception)<br/>PaddleOCR / PaddlePaddle не установлены."]
    n_paddle___default_threads(["_default_threads()<br/>Число CPU-потоков по умолчанию: от 1 до 8, чтобы не занимать все ядра."])
    n_paddle__PaddleSettings["PaddleSettings<br/>Параметры моделей PaddleOCR: устройство, потоки, имена моделей, DPI и размер батча. Layout и распознавание формул берут отсюда все настройки, поэтому прогон воспроизводим и не зависит от настроек конкретного модуля."]
    n_paddle__import_paddleocr(["import_paddleocr()<br/>Лениво импортировать PaddleOCR; если пакета нет — понятная ModelDependencyError."])
    n_paddle__common_kwargs(["common_kwargs()<br/>Аргументы, общие для всех модулей PaddleOCR 3.x."])
    n_paddle__result_data(["result_data()<br/>Результат модуля PaddleOCR -&gt; внутренний словарь (формат слегка отличается между версиями)."])
    n_paddle__pil_to_bgr(["pil_to_bgr()<br/>PIL.Image -&gt; numpy BGR (PaddleOCR ожидает BGR)."])
    n_paddle__png_to_bgr(["png_to_bgr()<br/>PNG-байты кропа -&gt; numpy BGR, как ожидает PaddleOCR."])
  end
  subgraph G_utils_pages["utils/pages.py"]
    direction TB
    n_pages__parse_page_spec(["parse_page_spec()<br/>'3', '5-9', '1,4,7-8' (с единицы) -&gt; отсортированные индексы с нуля. None -&gt; все страницы."])
  end
  subgraph G_utils_render["utils/render.py"]
    direction TB
    subgraph SG_n_render__PageRenderer["PageRenderer"]
      direction TB
      n_render__PageRenderer[["PageRenderer (protocol)<br/>Контракт растеризации PDF: число страниц и рендер страницы в PIL.Image. Extractors и layout получают его вместо конкретной библиотеки, поэтому PyMuPDF и pypdfium2 взаимозаменяемы (architecture §2)."]]
      n_render__PageRenderer_page_count(["PageRenderer.page_count()<br/>Сколько страниц в PDF."])
      n_render__PageRenderer_render_page(["PageRenderer.render_page()<br/>Отрендерить страницу с нуля в RGB с заданным DPI."])
    end
    subgraph SG_n_render__PyMuPdfRenderer["PyMuPdfRenderer"]
      direction TB
      n_render__PyMuPdfRenderer["PyMuPdfRenderer<br/>PageRenderer на PyMuPDF; держит открытый документ между вызовами, чтобы не переоткрывать файл."]
      n_render__PyMuPdfRenderer___init__(["PyMuPdfRenderer.__init__()<br/>Проверить зависимость при создании: так auto может переключиться на pdfium."])
      n_render__PyMuPdfRenderer__open(["PyMuPdfRenderer._open()<br/>Вернуть документ, переоткрыв его только при смене пути."])
      n_render__PyMuPdfRenderer_page_count(["PyMuPdfRenderer.page_count()<br/>Число страниц PDF."])
      n_render__PyMuPdfRenderer_render_page(["PyMuPdfRenderer.render_page()<br/>Отрендерить страницу в RGB с заданным DPI."])
    end
    subgraph SG_n_render__PdfiumRenderer["PdfiumRenderer"]
      direction TB
      n_render__PdfiumRenderer["PdfiumRenderer<br/>PageRenderer на pypdfium2 — запасной бэкенд, если PyMuPDF недоступен."]
      n_render__PdfiumRenderer___init__(["PdfiumRenderer.__init__()<br/>Импортировать pypdfium2; при отсутствии пакета бросает ImportError для auto-выбора."])
      n_render__PdfiumRenderer__open(["PdfiumRenderer._open()<br/>Вернуть документ, переоткрыв его только при смене пути."])
      n_render__PdfiumRenderer_page_count(["PdfiumRenderer.page_count()<br/>Число страниц PDF."])
      n_render__PdfiumRenderer_render_page(["PdfiumRenderer.render_page()<br/>Отрендерить страницу в RGB; pypdfium2 масштабирует от 72 DPI."])
    end
    n_render__get_renderer(["get_renderer()<br/>Выбрать бэкенд растеризации: auto перебирает PyMuPDF и pypdfium2, явное имя — конкретный."])
  end

  n_paddle__PaddleSettings --> n_paddle___default_threads
  n_paddle__common_kwargs --> n_paddle__PaddleSettings
  n_paddle__import_paddleocr -.->|"бросает"| n_paddle__ModelDependencyError
  n_paddle__png_to_bgr --> n_paddle__pil_to_bgr
  n_render__get_renderer -->|"создаёт"| n_render__PyMuPdfRenderer
  n_render__get_renderer --> n_render__PdfiumRenderer
  n_render__PyMuPdfRenderer -.->|"реализует"| n_render__PageRenderer
  n_render__PdfiumRenderer -.->|"реализует"| n_render__PageRenderer
  n_render__PyMuPdfRenderer_page_count --> n_render__PyMuPdfRenderer__open
  n_render__PyMuPdfRenderer_render_page --> n_render__PyMuPdfRenderer__open
  n_render__PdfiumRenderer_page_count --> n_render__PdfiumRenderer__open
  n_render__PdfiumRenderer_render_page --> n_render__PdfiumRenderer__open

  classDef external stroke-dasharray: 4 3,fill:#f4f4f4,color:#555
  classDef todo fill:#fbf3df,stroke:#9a7b3f,stroke-dasharray: 3 3
  classDef pseudo fill:#eef4fb,stroke:#5b7fa6,stroke-dasharray: 2 2
```

## 7. Вспомогательный скрипт: scripts/model_demo.py

Демо-прогон модельной части: повторяет путь `recognize_formulas()` и сохраняет JSON и debug-картинки. В pipeline не входит; `parse_pages()` дублирует `utils.pages.parse_page_spec()`.

```mermaid
%%{init: {"themeVariables": {"fontSize": "20px", "fontFamily": "system-ui, sans-serif"}, "themeCSS": ".nodeLabel, .edgeLabel, .cluster-label { font-size: 20px; }", "flowchart": {"nodeSpacing": 100, "rankSpacing": 150, "padding": 24, "wrappingWidth": 480, "htmlLabels": true, "useMaxWidth": false}}}%%
flowchart TB
  subgraph G_demo_demo["scripts/model_demo.py"]
    direction TB
    n_demo__parse_pages(["parse_pages()<br/>Разобрать спецификацию страниц ('5-9', с единицы) в индексы с нуля; None — все страницы."])
    n_demo__main(["main()<br/>Демо-прогон модельной части: PDF -&gt; формулы LaTeX, JSON с диагностикой и debug-картинки."])
  end
  subgraph G_demo_ext["Внешние связи и константы"]
    direction TB
    n_imgm__recognize_formulas(["recognize_formulas()<br/>Модельная ветка каскада: регионы формул -&gt; кропы -&gt; один batch распознавателя -&gt; LaTeX. include_inline=True отключает правило drop_inline_formulas. Layout-регионы фильтруются правилами, LaTeX проходит через apply_latex и check_latex; результат — ModelRun."]):::external
    n_lay_paddle__PaddleLayout["PaddleLayout<br/>LayoutAdapter на PP-DocLayout (PaddleOCR 3.x): растеризует страницы и возвращает регионы. Модель работает на CPU; тяжёлый импорт PaddleOCR откладывается до первого detector."]:::external
    n_paddle__PaddleSettings["PaddleSettings<br/>Параметры моделей PaddleOCR: устройство, потоки, имена моделей, DPI и размер батча. Layout и распознавание формул берут отсюда все настройки, поэтому прогон воспроизводим и не зависит от настроек конкретного модуля."]:::external
    n_pages__parse_page_spec(["parse_page_spec()<br/>'3', '5-9', '1,4,7-8' (с единицы) -&gt; отсортированные индексы с нуля. None -&gt; все страницы."]):::external
    n_rec__get_recognizer(["get_recognizer()<br/>Фабрика распознавателя по Config.formula_recognizer; тяжёлый импорт — ленивый."]):::external
    n_render__get_renderer(["get_renderer()<br/>Выбрать бэкенд растеризации: auto перебирает PyMuPDF и pypdfium2, явное имя — конкретный."]):::external
  end

  n_demo__main --> n_demo__parse_pages
  n_demo__main --> n_paddle__PaddleSettings
  n_demo__main --> n_render__get_renderer
  n_demo__main --> n_lay_paddle__PaddleLayout
  n_demo__main --> n_imgm__recognize_formulas
  n_demo__main --> n_rec__get_recognizer
  n_demo__parse_pages -.->|"дублирует"| n_pages__parse_page_spec

  classDef external stroke-dasharray: 4 3,fill:#f4f4f4,color:#555
  classDef todo fill:#fbf3df,stroke:#9a7b3f,stroke-dasharray: 3 3
  classDef pseudo fill:#eef4fb,stroke:#5b7fa6,stroke-dasharray: 2 2
```
