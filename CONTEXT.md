# CONTEXT.md — synthic

> Зерно для агента. Проверяй факты в ANALYZE и актуализируй на каждой фазе.
> Источники истины: `AGENTS.md` (процесс), `docs/ARCHITECTURE.md` (D1–D7),
> `TECHDEBT.md` (отложенное), указания владельца в чате.

## Что это

Независимая open-source библиотека (PyPI, MIT, публичный GitHub):
генератор синтетических данных для PostgreSQL. Импортируют в чужой код.
Стек исчерпывается разделом ниже — не выдумывать интеграции.

## Стек (зафиксирован)

- Python ≥3.10, SQLAlchemy ≥2.0 (sync + async), Faker ≥18
  (в `pyproject.toml` пока 3.9 / SA 1.4 — TD-01, фаза 5)
- pytest + pytest-cov (гейт 90%), pytest-asyncio, ruff, mypy strict
- pre-commit: ruff на pre-commit; mypy + pyscn на pre-push — конфиг в AGENTS.md
- hatchling, src-layout (`src/synthic`), uv.lock; dev-deps в `[dependency-groups]`
- extras: `postgres` (psycopg2-binary, geoalchemy2, shapely), `async` (asyncpg)
- Integration: **hybrid** Postgres — раздел ниже
- `AGENTS.md` в `.gitignore` (локальный)

## Тесты (hybrid)

Один прогон: `uv run --all-extras --group dev pytest tests`.
Фикстура: `tests/integration/conftest.py`.

- `tests/unit` — без БД, Docker не стартует.
- `tests/integration` — живой PostgreSQL/PostGIS:
  - `DATABASE_URL` **нет** → testcontainers (`postgis/postgis:15-3.3`), нужен Docker.
  - `DATABASE_URL` **есть** → этот URL (compose `:5433`, CI service, локальный инстанс).
- Не поднимать контейнер из unit-тестов и не делать session-autouse на engine.
- Compose (`make docker-up`) — опциональный override.
- Async integration: фикстура `async_session` (URL `postgresql+asyncpg://` из того же `pg_url`).

Агентам: новые integration-тесты берут `session` / `sample_users` /
`async_session` из `tests/integration/conftest.py`. Не хардкодить localhost:5433.
Не дублировать подъём БД.

## Текущая фаза

Фаза 3 закоммичена (`68e9502`). Push не делали. Поля —
`Annotated[..., Field / Ref / SelfRef]` и `@derived`. В том же коммите:
`save(session)` отдаёт сессию прогона в `Ref`; курсор именованного `Ref`
живёт в `context.refrigerator_cache` по `id(ref)`; плохая локаль и провайдеры
в `json_schema` — `SynthicConfigError`.

Фаза 4 (Sources) — REVIEW: условный аппрув закрыт, ждёт «коммить».
Движок в `sources/` (`RowCursor`). Публичный источник — только `Ref(...)`.
Подкласс `Refrigerator` и `@field(source=...)` удалены. Async:
`await OrderGen(...).save(async_session)`; `AsyncGenerator` — обёртка над тем
же путём. Streaming-ключ проверяется при `load()` (`SynthicConfigError`, если
не PK и не unique+NOT NULL). `how_many` из `Ref`. Advance только у курсора,
который строка уже читала. Безымянный курсор сеется как `seed + индекс поля`
в `schema.order`. Async streaming предзагружает до `how_many` строк.
TD-06 закрыт. TD-30 и TD-31 открыты (INFO ревью). TD-25..29 не в этой фазе.
Прогон: **203 passed**, coverage **97.44%** (`env -u DATABASE_URL`).
ruff=0, mypy strict=0, pre-commit оба stage зелёные.

Черновик breaking-заметок: `docs/UNRELEASED.md`. `CHANGELOG.md` — фаза 5.

## Журнал фаз

### Фаза 2 — 2026-09-21

- Слой `src/synthic/writers/` (orm/bulk/copy + `aio/`). Writer / AsyncWriter —
  приватные Protocol. В `__all__`: `GenerationResult`, `AsyncGenerator`.
- `save(..., *, commit=False, checkpoint_every=None) -> GenerationResult`.
  Без `commit=True` только flush/execute/COPY в транзакции сессии.
  `checkpoint_every` только вместе с `commit=True` (`SynthicConfigError` иначе).
- COPY на `session.connection()` (не `engine.raw_connection()`); text-escape
  `\`, `\t`, `\n`, `\r`; NULL = `\N`.
- `AsyncGenerator(UserGen(...)).save(async_session: AsyncSession)`. Генерация
  sync. Async COPY: `SELECT 1` на соединении сессии, затем asyncpg
  `copy_to_table` (иначе автокоммит вне транзакции SA).
- Integration: rollback без commit откатывает orm/bulk/COPY (sync+async);
  `commit=True` видно в новой сессии; dirty COPY + границы батчей.
- README / README.ru: no-commit политика.
- Baseline фазы 2: **149 passed**, coverage **96.82%**, ruff=0, mypy strict=0,
  pre-commit оба stage зелёные.
- Push не делали.

### Фаза 1 — 2026-09-21

- `SynthicError` + иерархия; deprecated `Syntic*` через
  `exceptions._ALIAS_TO_CANONICAL` (включая `SynticRuntimeError`).
- `RandomSource(seed, worker_id=0)`, `GenerationContext` + `faker_for`,
  `py.typed`; `types.py` удалён.
- Коммит: `0d43768`. Push не делали.

### Фаза 0 — 2026-09-18

- Коммит реструктуризации: `7ffe039`. Коммит baseline: `e16ff31`.
- Hybrid Postgres, pre-commit, `core.py` удалён. Push не делали.

## Публичный API сейчас (`synthic.__all__`)

`Generator`, `AsyncGenerator`, `GenerationResult`, `Field`,
`Ref`, `SelfRef`, `derived`, `RowView`, `ValueStrategy`, `register_strategy`,
`field`, `self_reference`, `NULL`, `FieldMode`, `FieldMeta`, канонические
`Synthic*`, deprecated `Syntic*` (включая `SynticRuntimeError`).

`RandomSource` / `GenerationContext` / `GeneratorSchema` / writers — не в `__all__`.

## Карта кода сейчас (ещё не целевая)

`schema.py`, `strategies/` (включая `contrib/` geo, jsonb, array), `sources/`
(`RowCursor`, memory/streaming + `aio/`), `writers/` (orm/bulk/copy + `aio/`),
`generator`, `fields`, `markers`, `random`, `context`, `exceptions`, `cli`,
`py.typed`. `refrigerator.py` удалён.
