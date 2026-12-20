# ADR 0002: Страницы и вертикальные зоны в EPUB

**Статус:** принято для реализации и проверки на прототипе
**Дата:** 2026-12-20
**Связанные требования:** `MVP-LOC-004`…`MVP-LOC-006`

## Контекст

По ТЗ каждый элемент должен иметь номер страницы и приблизительное вертикальное положение: `top`, `middle`, `bottom`.

У PDF/DjVu страницы существуют непосредственно. У reflowable EPUB собственной устойчивой пагинации нет: видимая страница зависит от viewport, шрифтов, CSS, устройства и reader. CFI/DOM anchor однозначнее исходного документа, но сам по себе не удовлетворяет требованию о странице.

Нельзя выдавать порядковый номер XHTML-файла или главы за номер страницы без явной пометки.

## Решение

Поддержать три режима.

### 1. Fixed-layout EPUB и EPUB с page-list

Использовать исходные страницы, spread/page-list и доступные anchors. Сохранять тип страницы как `fixed_layout` или `page_list`.

### 2. Reflowable EPUB: синтетическая пагинация

Создавать **пагинированную проекцию** EPUB с помощью браузерного renderer, например Playwright + epub.js или эквивалентного инструмента.

Для воспроизводимости фиксируется `PaginationProfile`:

- engine и версия;
- viewport width/height;
- device scale factor;
- font scale и явные настройки шрифтов;
- режим one/two pages, если применимо;
- CSS/settings overrides;
- версия pagination adapter.

Исходный EPUB не изменяется. В рабочей DOM-проекции элементы evidence получают стабильные временные идентификаторы, например `data-book-meta-id`. После layout/pagination для каждого идентификатора вычисляются:

- synthetic page number;
- element client rect/bbox;
- `top/middle/bottom` по вертикальному центру;
- связь с исходным CFI/DOM path.

Native MathML и assets извлекаются из исходного DOM, а не OCR-ируются из browser screenshot. Browser rendering нужен для Location и visual fallback, а не заменяет DOM track.

### 3. Pagination unavailable

Если renderer не может обработать книгу:

- сохраняются доступные `FlowAnchor`, CFI, DOM path, spine index и progress;
- страница не выдумывается;
- создаётся `ExtractionIssue(code="epub_pagination_unavailable")`;
- результат помечается как неполный относительно `MVP-LOC-001`.

Это аварийный частичный результат, а не полноценное выполнение требования о странице.

## Формат результата

Концептуальный пример:

```json
{
  "page": {
    "index": 41,
    "label": "42",
    "kind": "synthetic"
  },
  "flow": {
    "spine_index": 4,
    "href": "text/ch02.xhtml",
    "epub_cfi": "epubcfi(...)"
  },
  "vertical_zone": "top",
  "pagination_profile": {
    "engine": "chromium",
    "viewport": [800, 1200],
    "font_scale": 1.0
  }
}
```

Точные имена полей определяет целевая Pydantic-схема; обязательны смысл, тип страницы и воспроизводимый профиль.

## Альтернативы

### Только CFI/DOM

Просто и точно относительно EPUB, но не даёт страницу/зону. Недостаточно для согласованного ТЗ.

### EPUB → PDF через Calibre или другой конвертер

Позволяет быстро получить страницы, но усложняет обратное отображение PDF-регионов на DOM/MathML и может изменить структуру. Допустимо как экспериментальный backend, но не как обязательный единственный путь.

### Печать каждого XHTML отдельно

Проще реализовать, но ломает сквозную пагинацию книги и CSS/связи между spine items. Не использовать без явной пометки ограничения.

### OCR browser screenshot для всех элементов

Теряет преимущество native MathML/DOM и неоправданно расходует ресурсы. Запрещено как замена DOM track при доступном native evidence.

## Последствия

- В `Location` должны сосуществовать page и flow anchors.
- Номер страницы должен иметь тип (`physical`, `page_list`, `fixed_layout`, `synthetic`).
- Golden tests должны фиксировать pagination profile и проверять стабильность mapping.
- Изменение renderer/viewport может изменить страницы; это новая пагинированная проекция, а не silently updated evidence.
- При сравнении результатов разных профилей первичным идентификатором остаётся CFI/DOM/element id, а не synthetic page number.
