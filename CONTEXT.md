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

Агентам: новые integration-тесты берут `session` / `sample_users` из
`tests/integration/conftest.py`. Не хардкодить localhost:5433. Не дублировать
подъём БД.

## Текущая фаза

Фаза 1 (Foundation) — REVIEW, ждёт «коммить» по Planned commit.
Следующая фаза (2 Writers) — только после OK владельца. CHANGELOG — фаза 5.

## Журнал фаз

### Фаза 1 — 2026-09-21

- `SynthicError` + `SynthicRuntimeError` / `Exhausted` / `Dependency` / `Type` /
  `Config`. Deprecated `Syntic*` — PEP 562 + `DeprecationWarning` (включая
  `SynticRuntimeError` → `SynthicRuntimeError`; список алиасов один —
  `exceptions._ALIAS_TO_CANONICAL`).
- `core.py` уже не было (фаза 0). Удалён `types.py`; контекст — `context.py`.
- `RandomSource(seed, worker_id=0)` вместо `ThreadSafeRandom`; не
  `threading.get_ident()`. `Generator` и `Refrigerator` принимают `worker_id`.
- `GenerationContext`: `random`, seeded `faker`, `faker_for(locale)` (кэш + тот
  же seed, включая `0`). `session` пока `Any` — TD-16.
- `py.typed` (PEP 561).
- Детерминизм: одинаковый seed (включая `0`) → тот же поток; другой `worker_id`
  меняет поток; selfref через `context.random`; locale `de_DE` сеется.
- Selfref на уровне `Generator` всё ещё смотрит `generated_values[field_name]`,
  не PK — фаза 3. Faker unique при исчерпании — `f"{base}_{int}"` (фаза 3).
- `save()` коммитит (TD-03); COPY dirty — фаза 2 (TD-04). В `_save_bulk` /
  `_save_copy` уже есть защитные пропуски None/негенерируемого PK (фаза 0,
  покрыто integration) — не считать работой фазы 2.
- Baseline фазы 1: **103 passed**, coverage **94.91%** (branch), ruff=0,
  mypy strict=0, pre-commit оба stage зелёные (включая pyscn).
- Push не делали. Planned commit фазы 1 — в чате REVIEW.

### Фаза 0 — 2026-09-18

- Коммит реструктуризации: `7ffe039` (src-layout, hatchling/uv). `CONTEXT.md` тогда не входил.
- Сбор пакета: `GenerationContext` + `from __future__ import annotations`.
- `@field(provider=)` → `FieldMode.FAKER`; `@self_reference` через `dataclasses.replace`.
- Удалён `core.py`.
- Тесты разложены: `tests/unit` / `tests/integration`; корневые `tests/test_*.py` сняты.
- Hybrid Postgres (testcontainers / `DATABASE_URL`); пояснение в README, CONTEXT, ARCHITECTURE.
- `[dependency-groups] dev` + `testcontainers` + `pre-commit`; `.pre-commit-config.yaml` как в AGENTS.md.
- Baseline: **79 passed**, coverage **94.42%** (branch), ruff=0, mypy strict=0, pre-commit оба stage зелёные (включая pyscn).
- `mypy python_version = 3.10` (TD-01).
- Коммит фазы 0: `e16ff31`. Push не делали.

## Публичный API сейчас (`synthic.__all__`)

`Generator`, `Refrigerator`, `field`, `self_reference`, `NULL`, `FieldMode`,
`FieldMeta`, канонические `SynthicError` / `SynthicConfigError` /
`SynthicExhaustedError` / `SynthicDependencyError` / `SynthicTypeError` /
`SynthicRuntimeError`, deprecated-алиасы `SynticError` /
`SynticExhaustedError` / `SynticDependencyError` / `SynticTypeError` /
`SynticRuntimeError`.

`RandomSource` и `GenerationContext` — не в `__all__` (импорт из
`synthic.random` / `synthic.context`).

## Карта кода сейчас (ещё не целевая)

Плоские модули в `src/synthic/`: `generator`, `refrigerator`, `strategies`,
`fields`, `markers`, `random` (`RandomSource`), `context` (`GenerationContext`),
`exceptions`, `cli`, `py.typed`. `types.py` нет.

Пакеты `strategies/` `sources/` `writers/`, `schema.py` — фазы 2–4.
