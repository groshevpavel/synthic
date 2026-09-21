# TECHDEBT.md — synthic

Находки вне текущей фазы. Не чинить молча: либо следующая фаза по плану, либо OK владельца.

## Открыто

| ID | Что | Почему оставили | Куда |
|---|---|---|---|
| TD-01 | `requires-python >= 3.9`, `sqlalchemy>=1.4`, ruff `target-version = py39`, shim `typing-extensions` | Матрица версий — фаза 5. `mypy python_version` уже 3.10: текущий mypy 3.9 не принимает | Фаза 5 |
| TD-03 | `Generator.save()` коммитит сессию (orm/bulk/COPY raw_conn) | D1 — фаза 2. Тесты сейчас завязаны на commit | Фаза 2 |
| TD-04 | COPY: нет round-trip «грязных» `\t \n \r \\` / unicode; экранирование ещё не D1 | Обязательный кейс фазы 2. Happy-path COPY есть | Фаза 2 |
| TD-06 | `RefrigeratorStrategy` хардкодит `how_many=100`; advance всех источников | D5 — фаза 4 | Фаза 4 |
| TD-07 | `ValueStrategy` — ABC, не публичный Protocol; нет `register_strategy()` | D4 — фаза 3 | Фаза 3 |
| TD-08 | `FieldMode.GEO` / `JSON_BUILDER` / `ARRAY` есть, стратегий нет | README обещает; contrib — фаза 3 | Фаза 3 |
| TD-10 | Нет CHANGELOG, GitHub Actions | Фаза 5 | Фаза 5 |
| TD-12 | `ignore_missing_imports = true` в mypy | Ослабление strict; не ужесточать до матрицы extras | Фаза 5 / по необходимости |
| TD-13 | `AGENTS.md` в `.gitignore` | Намеренно локальный файл агента | Когда решим публиковать процесс |
| TD-14 | `Dockerfile.test` ставит pytest через pip, без testcontainers | Образ рассчитан на `DATABASE_URL` из compose (hybrid override) | Фаза 5 CI |
| TD-15 | Coverage ~95%; недобитые ветки — defensive (`__model__ is None` после уже проверенного пути, abstract `pass`) | Не опускали гейт 90 | по месту, не блокер |
| TD-16 | `GenerationContext.session: Any` (нет `Session \| None` / Protocol) | Sync+async сессии появятся в фазах 2/4; не тащить SA Session в foundation | Фаза 2 (writers) или 4 |
| TD-17 | Часть unit-тестов читает приватные `_rng` / `_worker_id` / `_data` | Дешёвые контракты на внутренности; публичный API не расширяли | по месту, когда появится публичный хук |

## Закрыто в фазе 1

- TD-02 — канонические `Synthic*` в `__all__`, включая `SynthicConfigError`
- TD-05 — `RandomSource` + `context.faker_for` (seeded locale cache); selfref через `context.random`
- TD-09 — `src/synthic/py.typed`
- TD-11 — deprecated `Syntic*` (включая `SynticTypeError` и `SynticRuntimeError`) в `__all__` и PEP 562
- `types.py` удалён; контекст живёт в `context.py`
- Drive-by на территории фазы 2 (не закрывает TD-03/TD-04): `_save_bulk` пропускает `None` PK; `_save_copy` не шлёт негенерируемый PK. Уже в фазе 0, покрыто integration. Полный D1 — фаза 2.

## Закрыто в фазе 0

- Сбор тестов (`GenerationContext` в рантайм-аннотации) — `from __future__ import annotations` в `strategies.py`
- `core.py` удалён (мёртвый дубль)
- ruff = 0, mypy `--strict` = 0 на `src/synthic`
- pre-commit (оба stage, включая pyscn)
- `[dependency-groups] dev`, hybrid integration (testcontainers / `DATABASE_URL`)
