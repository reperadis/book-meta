# Architecture Decision Records

ADR фиксируют значимые архитектурные решения, контекст, альтернативы и последствия. Они не описывают фактический прогресс реализации.

## Индекс

1. [`0001-dual-track-pipeline.md`](0001-dual-track-pipeline.md) — модульный монолит, Paged/DOM tracks, candidates и MetadataResolver.
2. [`0002-epub-pagination.md`](0002-epub-pagination.md) — page-list/fixed-layout, synthetic pagination и fallback для reflowable EPUB.

## Формат новых ADR

```text
NNNN-short-title.md

# ADR NNNN: Название
Статус: proposed | accepted | superseded | rejected
Дата
Контекст
Решение
Альтернативы
Последствия
Правила реализации / проверка решения
```

При отмене решения старый ADR не удаляется: создаётся новый ADR, а в старом указывается `superseded by ...` и ссылка на замену.
