# TECHDEBT.md — synthic

Находки вне текущей фазы. Не чинить молча: либо следующая фаза по плану, либо OK владельца.

## Принято в фазе 0

| ID | Что | Почему оставили | Куда |
|---|---|---|---|
| TD-01 | `requires-python >= 3.9`, `sqlalchemy>=1.4`, ruff `target-version = py39`, shim `typing-extensions` | Матрица версий — фаза 5. `mypy python_version` уже 3.10: текущий mypy 3.9 не принимает | Фаза 5 |
| TD-02 | Публичный API `Syntic*` (опечатка), нет `Synthic*` / `SynthicConfigError` | D7 — фаза 1 | Фаза 1 |
| TD-03 | `Generator.save()` коммитит сессию (orm/bulk/COPY raw_conn) | D1 — фаза 2. Тесты сейчас завязаны на commit | Фаза 2 |
| TD-04 | COPY: нет round-trip «грязных» `\t \n \r \\` / unicode | Обязательный кейс фазы 2. В фазе 0 есть только happy-path COPY | Фаза 2 |
| TD-05 | `SelfReferenceStrategy` и Faker locale ходят в глобальный `random` / новый `Faker()` | D2 — фаза 1 (`RandomSource`, seeded locale cache) | Фаза 1 |
| TD-06 | `RefrigeratorStrategy` хардкодит `how_many=100`; advance всех источников | D5 — фаза 4 | Фаза 4 |
| TD-07 | `ValueStrategy` — ABC, не публичный Protocol; нет `register_strategy()` | D4 — фаза 3 | Фаза 3 |
| TD-08 | `FieldMode.GEO` / `JSON_BUILDER` / `ARRAY` есть, стратегий нет | README обещает; contrib — фаза 3 | Фаза 3 |
| TD-09 | Нет `py.typed` | PEP 561 — фаза 1 | Фаза 1 |
| TD-10 | Нет CHANGELOG, GitHub Actions | Фаза 5 | Фаза 5 |
| TD-11 | `SynticTypeError` / `SynticRuntimeError` не в `synthic.__all__` | Иерархия и алиасы — фаза 1 | Фаза 1 |
| TD-12 | `ignore_missing_imports = true` в mypy | Ослабление strict; не ужесточать до матрицы extras | Фаза 5 / по необходимости |
| TD-13 | `AGENTS.md` в `.gitignore` | Намеренно локальный файл агента | Когда решим публиковать процесс |
| TD-14 | `Dockerfile.test` ставит pytest через pip, без testcontainers | Образ рассчитан на `DATABASE_URL` из compose (hybrid override) | Фаза 5 CI |
| TD-15 | Coverage 94%; недобитые ветки — defensive (`__model__ is None` после уже проверенного пути, abstract `pass`) | Не опускали гейт 90 | по месту, не блокер |

## Закрыто в фазе 0

- Сбор тестов (`GenerationContext` в рантайм-аннотации) — `from __future__ import annotations` в `strategies.py`
- `core.py` удалён (мёртвый дубль)
- ruff = 0, mypy `--strict` = 0 на `src/synthic`
- pre-commit (оба stage, включая pyscn)
- `[dependency-groups] dev`, hybrid integration (testcontainers / `DATABASE_URL`)
