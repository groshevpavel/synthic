# Synthic — целевая архитектура (decision record)

Статус: решения приняты владельцем проекта (2026-09-18). Изменение любого пункта
D1–D7 — только через [CHALLENGE] с явным одобрением владельца.

Редакция 2026-09-21 (одобрено владельцем): публичная форма полей — Annotated-DSL
(`Field` / `Ref` / `SelfRef` / `@derived`), см. раздел «Целевой DSL»; правки
в D3 и D5, скоуп фаз 3–4 расширен соответственно.

Дополнение 2026-09-22 (одобрено владельцем): `Field(provider=...)` принимает
`str | Callable` — typed-ссылку на метод Faker (`fake.name`); привязанный
инстанс никогда не вызывается, генерация — только на seeded-инстансе
генератора (D2). См. правила в «Целевой DSL».

Проект: независимая open-source библиотека (PyPI, MIT, публичный GitHub) —
генератор синтетических данных для PostgreSQL. Библиотеку импортируют в чужой
код; у неё нет внешних систем и источников требований, кроме этого документа,
`AGENTS.md` и указаний владельца.

## Инварианты идеи (сохраняются)

- Декларативный DSL поверх SQLAlchemy-моделей: наследник `Generator` с
  `__model__`, Annotated-поля (`Field` / `Ref` / `SelfRef`), `@derived`.
- `Ref(...)` — источник существующих данных для FK (memory + streaming).
- Три стратегии записи: ORM / bulk insert / PostgreSQL COPY.
- Топологическое разрешение зависимостей полей; self-reference деревья.
- PostGIS, thread-safety, детерминизм по seed, mypy strict.
- Граница продукта (2026-09-24, владелец): synthic работает только с
  существующими SQLAlchemy-моделями. Нет моделей → библиотека не подходит.
  Никакой reflection-генерации моделей из живой БД и никакого Table-mode
  в ядре — это территория sqlacodegen и подобных инструментов.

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
  fields.py        # FieldMeta (frozen) + публичные Field/Ref/SelfRef metadata
                   # + @derived; @field / @self_reference — deprecated алиасы
  schema.py        # GeneratorSchema: интроспекция + валидация + топо-сортировка
  strategies/      # base (публичный Protocol), registry, faker, callable,
                   # reference, selfref, static, enum, basic, contrib/{geo,jsonb}
  sources/         # RowCursor, memory, streaming (+ aio/ для async I/O)
  writers/         # base (Writer Protocol, GenerationResult), orm, bulk, copy
                   # (+ aio/ для async)
  generator.py     # тонкий оркестратор: schema → strategies → writer
```

## Целевой DSL (редакция 2026-09-21)

Публичная форма объявления генератора (принята владельцем; заменяет
декорированные пустые методы и подклассы источника):

```python
from typing import Annotated
from synthic import Generator, Field, Ref, SelfRef, derived, RowView

class OrderGen(Generator):
    __model__ = Order

    user_id: Annotated[int, Ref(User.id, mode="streaming")]
    amount: Annotated[float, Field(provider="pyfloat")]
    description: Annotated[str, Field(provider="sentence")]

    @derived(depends_on=["amount"])
    def amount_with_tax(self, row: RowView) -> float:
        return row["amount"] * 1.2
```

Правила:

- Декларативные поля — только `Annotated[T, Field/Ref/SelfRef(...)]`; аннотация
  несёт настоящий тип (mypy/IDE). Пустые декорированные методы уходят.
- `Field(provider=...)` принимает `str | Callable[..., Any]` (дополнение
  2026-09-22). Callable — typed-ссылка на метод Faker для автодополнения в IDE
  и fail-fast на опечатках:

  ```python
  fake = Faker()  # модульный инстанс — только для ссылок, никогда не вызывается

  class UserGen(Generator):
      __model__ = User

      name: Annotated[str, Field(provider=fake.name)]   # вместо provider="name"
  ```

  Нормализация — через `__name__` при построении схемы (D3); привязанный
  инстанс НИКОГДА не вызывается — значение генерируется на seeded-инстансе
  генератора (детерминизм D2 не нарушается). Несуществующий метод/провайдер —
  `SynthicConfigError` при определении класса, как и для строковой формы.
- Вычислимые поля — только `@derived` над методом с настоящим телом; доступ к
  уже сгенерированным полям — через параметр `row: RowView` (точная форма
  утверждается в ARCHITECT фазы 3).
- `Ref(...)` — единственная форма источника; имя поля однозначно маппится на
  колонку (legacy-правило совпадения имён атрибута и поля отменяется).
- Legacy: `@field` / `@self_reference` над методами работают с
  `DeprecationWarning` один минор (0.x), затем удаляются. Подкласс
  `Refrigerator` и `@field(source=...)` удалены в фазе 4 (библиотека ещё
  не опубликована).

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

(редакция 2026-09-21: публичная форма полей — Annotated-DSL, см. «Целевой DSL»)

- `__init_subclass__` на `Generator` строит `GeneratorSchema` при определении
  класса (кэш на классе, не на инстансе).
- Источник схемы — `get_type_hints(cls, include_extras=True)`: поля —
  `Annotated[T, Field/Ref/SelfRef(...)]`, вычислимые поля — методы `@derived`.
  Наследование полей по MRO — штатно через `get_type_hints`.
- Валидация сразу: неизвестные `depends_on`, циклы, несуществующий
  Faker-провайдер, `geo_type` без extra, self-reference без PK →
  `SynthicConfigError` при импорте, не в рантайме.
- Один механизм регистрации полей; параллельное сканирование `dir()` уходит
  вместе с deprecated-декораторами.
- Совместимость: `@field` / `@self_reference` над методами — deprecated-алиасы
  (DeprecationWarning) на один минор; внутренне приводятся к той же
  `FieldMeta`.

### D4. ValueStrategy — публичная точка расширения

- `ValueStrategy` — публичный Protocol + `register_strategy()`:
  пользовательские стратегии без форка.
- Реестр упорядочен; fallback-стратегия всегда последняя.

### D5. Источники данных — явные режимы, инлайн-конфигурация

(редакция 2026-09-21: подкласс Refrigerator уходит; публичная форма — `Ref(...)`)

- Публичная форма — инлайн-конфиг `Ref(User.id, mode="streaming", unique=True,
  batch_size=..., how_many=..., query=...)` в Annotated-поле генератора.
  Подкласс `Refrigerator` удалён в фазе 4 (не deprecated-алиас): библиотека
  ещё не используется.
- Движок (memory / streaming-keyset) — внутренний, живёт в `sources/`;
  один `RowCursor`, режимы отличаются только чтением следующей страницы.
- Семантика курсора: по умолчанию источник per-field (два FK на одну таблицу —
  два независимых курсора, без скрытой связности); общий курсор — только через
  явный именованный `Ref`, переиспользуемый в нескольких полях/генераторах.
  Seed безымянного курсора — `seed + индекс поля` в `schema.order` (не `hash()`).
- Keyset: для `mode="streaming"` валидация ключа при `load()` (первичный ключ
  либо unique и NOT NULL, иначе `SynthicConfigError`). Memory ключ не
  проверяет.
- Продвигаются только реально потреблённые источники.
- `how_many` берётся из `Ref`.

### D6. Async — sync core, async shell

- Генерация значений — чистый sync, общий код для обоих миров.
- Публичный async-вызов — `await OrderGen(...).save(async_session)` на том же
  классе. `sources/aio` — внутренний исполнитель SELECT. Публичного
  `AsyncRefrigerator` нет. COPY — через asyncpg.
- Async streaming предзагружает до `how_many` строк до генерации
  (`O(how_many)` памяти). Для большого источника — sync `save()` в потоке.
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
| 3. Schema+Strategies | `__init_subclass__` + `get_type_hints(include_extras=True)`; Annotated-DSL (`Field`/`SelfRef`/`@derived`); валидации; публичный Protocol; фиксы reference/selfref (TD-22, TD-23, selfref→PK); contrib geo/jsonb (ленивые импорты); deprecation `@field`/`@self_reference`; README на новую форму (TD-24) | ошибки конфигурации — при импорте; regression-тесты TD-22/TD-23; README Quick Start запускается |
| 4. Sources (sync+async) | `Ref(...)` инлайн-конфиг; memory/streaming split; валидация keyset-ключа; фиксы advance/how_many; async `await gen.save(async_session)`; удаление подкласса `Refrigerator` | integration обоих режимов, sync и async |
| 5. Release | матрица (requires-python ≥3.10, SA ≥2.0, ruff/mypy targets, убрать typing-extensions shim); CHANGELOG; GitHub Actions (matrix py × SA + postgres service); `python -m build` | зелёный CI, собранный wheel |
| 6. CLI (codegen + run) | `synthic codegen --models pkg.models`: инспектор моделей → IR → цепочка эвристик → эмиттер; точно из метаданных: FK→`Ref`, self-FK→`SelfRef`, unique/nullable, пропуск autoincrement PK; провайдеры — эвристики с `# TODO: review`; контракт: сгенерированный код импортируется (exec-тест). `synthic run`: топо-порядок генераторов по FK, no-commit по умолчанию (D1). argparse (stdlib), entry point `[project.scripts]`, пометка experimental. Без reflection БД и без Table-mode (граница продукта) | unit: codegen по тестовым моделям без БД + exec результата; integration: codegen → run на testcontainers, счётчики строк и FK-целостность |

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
- DSL (фаза 3): тело `@derived` реально вызывается (regression TD-22); поле
  простой аннотацией (`age: int`) генерирует значение без TypeError
  (regression TD-23); legacy `@field` над методом работает и даёт
  `DeprecationWarning`.
- Async: те же кейсы для `await Generator.save(async_session)` (pytest-asyncio).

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
