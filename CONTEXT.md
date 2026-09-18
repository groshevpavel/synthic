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

Фаза 0 (BOOTSTRAP) — реализация зелёная, ждёт Planned commit.
Следующая фаза (1 Foundation) — только после OK владельца.

## Журнал фаз

### Фаза 0 — 2026-09-18

- Коммит реструктуризации: `7ffe039` (src-layout, hatchling/uv). `CONTEXT.md` тогда не входил.
- Сбор пакета: `GenerationContext` + `from __future__ import annotations`.
- `@field(provider=)` → `FieldMode.FAKER`; `@self_reference` через `dataclasses.replace`.
- Удалён `core.py`.
- Тесты разложены: `tests/unit` / `tests/integration`; корневые `tests/test_*.py` сняты.
- Hybrid Postgres (testcontainers / `DATABASE_URL`); пояснение в README, CONTEXT, ARCHITECTURE.
- `[dependency-groups] dev` + `testcontainers` + `pre-commit`; `.pre-commit-config.yaml` как в AGENTS.md.
- Baseline: **79 passed**, coverage **94.42%** (branch), ruff=0, mypy strict=0, pre-commit оба stage зелёные (включая pyscn).
- `mypy python_version = 3.10` (TD-01). COPY dirty / D1–D7 — следующие фазы (TECHDEBT).
- Push не делали. Planned commit фазы 0 — в чате REVIEW.

## Публичный API сейчас (`synthic.__all__`)

`Generator`, `Refrigerator`, `field`, `self_reference`, `NULL`, `FieldMode`,
`FieldMeta`, `SynticError`, `SynticExhaustedError`, `SynticDependencyError`.

Опечатка `Syntic*` и отсутствие `Synthic*` — TD-02, фаза 1.

## Карта кода сейчас (ещё не целевая)

Плоские модули в `src/synthic/`: `generator`, `refrigerator`, `strategies`,
`fields`, `markers`, `random`, `types`, `exceptions`, `cli`.
Пакеты `strategies/` `sources/` `writers/`, `schema.py`, `context.py`,
`RandomSource` — фазы 1–4.
