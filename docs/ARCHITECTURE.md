# Synthic — целевая архитектура (decision record)

Статус: решения приняты владельцем проекта (2026-09-18). Изменение любого пункта
D1–D7 — только через [CHALLENGE] с явным одобрением владельца.

Проект: независимая open-source библиотека (PyPI, MIT, публичный GitHub) —
генератор синтетических данных для PostgreSQL. Библиотеку импортируют в чужой
код; у неё нет внешних систем и источников требований, кроме этого документа,
`AGENTS.md` и указаний владельца.

## Инварианты идеи (сохраняются)

- Декларативный DSL поверх SQLAlchemy-моделей: наследник `Generator` с
  `__model__`, декоратор `@field`, аннотации типов.
- `Refrigerator` — источник существующих данных для FK (memory + streaming).
- Три стратегии записи: ORM / bulk insert / PostgreSQL COPY.
- Топологическое разрешение зависимостей полей; self-reference деревья.
- PostGIS, thread-safety, детерминизм по seed, mypy strict.

## Зафиксированный стек

- Python ≥3.10, SQLAlchemy ≥2.0 (sync + async), Faker ≥18.
- pytest + pytest-cov (гейт `--cov-fail-under=90`), pytest-asyncio, ruff,
  mypy `strict=true`.
- pre-commit: local hooks через uv — ruff check/format на pre-commit,
  mypy + pyscn (`--select deadcode,deps`) на pre-push. Конфиг — в `AGENTS.md`,
  зафиксирован.
- hatchling, src-layout, uv.lock; dev-зависимости в `[dependency-groups]`
  (PEP 735); extras: `postgres` (psycopg2-binary, geoalchemy2, shapely),
  `async` (asyncpg).
- Integration-тесты: **hybrid** — testcontainers PostGIS по умолчанию;
  `DATABASE_URL` переключает на docker-compose / CI / локальный инстанс
  (фикстура `tests/integration/conftest.py`). Unit Docker не стартует.
  Один прогон: `pytest tests/`.

## Карта модулей (целевая)

```text
src/synthic/
  __init__.py      # только публичный API: __all__, __version__
  py.typed         # PEP 561
  exceptions.py    # SynthicError-иерархия + алиасы Syntic* (DeprecationWarning)
  markers.py       # NULL-сентинел, FieldMode
  random.py        # RandomSource: единая точка случайности, seeded, thread-local
  context.py       # GenerationContext — типизированное состояние одного прогона
  fields.py        # FieldMeta (frozen) + @field / @self_reference
  schema.py        # GeneratorSchema: интроспекция + валидация + топо-сортировка
  strategies/      # base (публичный Protocol), registry, faker, callable,
                   # reference, selfref, static, enum, basic, contrib/{geo,jsonb}
  sources/         # base (Refrigerator), memory, streaming (+ aio/ для async)
  writers/         # base (Writer Protocol, GenerationResult), orm, bulk, copy
                   # (+ aio/ для async)
  generator.py     # тонкий оркестратор: schema → strategies → writer
```

## Решения

### D1. Транзакции — вызывающий владеет транзакцией

- `Generator` никогда не коммитит чужую сессию. `save()` по умолчанию только
  flush/execute; коммит — явный opt-in (`commit=True`).
- Checkpointing гигантских загрузок — отдельный документированный параметр,
  выключен по умолчанию.
- COPY работает на соединении самой сессии (та же транзакция), с корректным
  экранированием `\`, `\t`, `\n`, `\r`.
- `save()` возвращает `GenerationResult(rows, batches, strategy, elapsed)`.

Обоснование: `session.commit()` внутри библиотеки коммитит ВСЁ незакоммиченное
в сессии вызывающего, ломает атомарность и тестовый rollback-паттерн; COPY на
отдельном raw-соединении (текущая реализация) живёт вне транзакции сессии
вообще.

### D2. Детерминизм — единая точка случайности

- Вся случайность — только через `context.random` (RandomSource) и
  `context.faker` (seeded; локализованные инстансы кэшируются и сеются тем же
  seed).
- Контракт: одинаковый seed → идентичный поток значений в однопоточном режиме;
  закреплён тестом.
- Многопоточность: seed + стабильный порядковый номер потока (не
  `threading.get_ident()`); семантика документируется.

Обоснование: текущая SelfReferenceStrategy ходит в глобальный `random`, а
смена локали создаёт несидированный Faker — seed не воспроизводит результат.

### D3. Схема генератора — валидация при определении класса

- `__init_subclass__` на `Generator` строит `GeneratorSchema` при определении
  класса (кэш на классе, не на инстансе).
- Валидация сразу: неизвестные `depends_on`, циклы, несуществующий
  Faker-провайдер, `geo_type` без extra, self-reference без PK →
  `SynthicConfigError` при импорте, не в рантайме.
- Один механизм регистрации полей (декоратор → `__synthic_fields__`), без
  параллельного сканирования `dir()`.

### D4. ValueStrategy — публичная точка расширения

- `ValueStrategy` — публичный Protocol + `register_strategy()`:
  пользовательские стратегии без форка.
- Реестр упорядочен; fallback-стратегия всегда последняя.

### D5. Источники данных — явные режимы

- `Refrigerator` разделяется на Memory/Streaming с общим базовым.
- Keyset: валидация ключа при `load()` (unique + NOT NULL, иначе понятная
  ошибка).
- Продвигаются только реально потреблённые источники (сейчас — все подряд на
  каждую строку).
- `how_many` не хардкодить (сейчас 100 в reference-стратегии).

### D6. Async — sync core, async shell

- Генерация значений — чистый sync, общий код для обоих миров.
- `AsyncGenerator` / `AsyncRefrigerator` — только I/O-специализации поверх
  `AsyncSession` (`writers/aio`, `sources/aio`; COPY через asyncpg).
- Дублирование иерархий запрещено.

### D7. Ошибки

- `SynthicError` базовый; `SynthicConfigError` (валидация схемы),
  `SynthicExhaustedError`, `SynthicDependencyError`, `SynthicTypeError`.
- `Syntic*` — алиасы с `DeprecationWarning` на один минорный релиз.

## План фаз

Каждая фаза — полный цикл ANALYZE+ASK → ARCHITECT+ASK → IMPLEMENT → TEST+ASK →
REVIEW; новая фаза — только с одобрения владельца.

| Фаза | Содержание | Критерий выхода |
|---|---|---|
| 0. Bootstrap | git intake + Planned commit реструктуризации; починка сбора тестов; unit зелёные; ruff=0, mypy strict=0; integration через docker-compose; миграция dev-зависимостей в `[dependency-groups]` + pre-commit (install + конфиг из AGENTS.md); CONTEXT.md + TECHDEBT.md | зелёный baseline, отчёт с coverage |
| 1. Foundation | exceptions + алиасы; удаление core.py; RandomSource везде (включая selfref); типизированный GenerationContext; py.typed | детерминизм-тест зелёный |
| 2. Writers (sync+async) | слой writers; no-commit дефолт; COPY на соединении сессии + экранирование; GenerationResult; async-варианты | integration: rollback откатывает всё (включая COPY); round-trip «грязных» данных |
| 3. Schema+Strategies | `__init_subclass__`; валидации; публичный Protocol; фиксы reference/selfref; contrib geo/jsonb (ленивые импорты) | ошибки конфигурации — при импорте |
| 4. Sources (sync+async) | memory/streaming split; валидация keyset-ключа; фиксы advance/how_many; AsyncRefrigerator | integration обоих режимов, sync и async |
| 5. Release | матрица (requires-python ≥3.10, SA ≥2.0, ruff/mypy targets, убрать typing-extensions shim); CHANGELOG; GitHub Actions (matrix py × SA + postgres service); `python -m build` | зелёный CI, собранный wheel |

## Обязательные тест-кейсы корректности

- COPY: экранирование `\t`, `\n`, `\r`, `\\`; NULL-маркер `\N`; границы батчей;
  round-trip «грязных» данных (табы, переносы, unicode) в integration.
- Keyset pagination: неуникальный/NULL ключ → понятная ошибка; точная граница
  `how_many`; пустой результат; дедупликация в unique-режиме.
- Детерминизм: одинаковый seed → идентичная последовательность (unit-тест,
  включая selfref и смену локали faker).
- Транзакции: после `save()` без `commit=True` rollback сессии откатывает ВСЁ
  (включая COPY); `commit=True` коммитит.
- Faker unique: исчерпание → `SynthicExhaustedError` единообразно во всех
  стратегиях.
- Async: те же кейсы для AsyncGenerator/AsyncRefrigerator (pytest-asyncio).

## Definition of Done (production-ready)

- pytest зелёный: unit + integration (sync и async); coverage ≥90%.
- `ruff check` = 0 и `mypy --strict` = 0 на всём src.
- pre-commit зелёный на обоих stages (включая pyscn: нет мёртвого кода и
  неиспользуемых зависимостей).
- `python -m build` собирает sdist/wheel без предупреждений; CI зелёный.
- README соответствует коду (Quick Start реально запускается), CHANGELOG
  ведётся.
- Мёртвого кода нет; `__all__` полон и корректен; `py.typed` в пакете.
- Детерминизм по seed подтверждён тестом; no-commit политика
  задокументирована и покрыта rollback-тестами.
