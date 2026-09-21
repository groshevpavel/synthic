# TECHDEBT.md — synthic

Находки вне текущей фазы. Не чинить молча: либо следующая фаза по плану, либо OK владельца.

## Открыто

| ID | Что | Почему оставили | Куда |
|---|---|---|---|
| TD-01 | `requires-python >= 3.9`, `sqlalchemy>=1.4`, ruff `target-version = py39`, shim `typing-extensions` | Матрица версий — фаза 5. `mypy python_version` уже 3.10 | Фаза 5 |
| TD-06 | `RefrigeratorStrategy` хардкодит `how_many=100`; advance всех источников | D5 — фаза 4 | Фаза 4 |
| TD-07 | `ValueStrategy` — ABC, не публичный Protocol; нет `register_strategy()` | D4 — фаза 3 | Фаза 3 |
| TD-08 | `FieldMode.GEO` / `JSON_BUILDER` / `ARRAY` есть, стратегий нет | README обещает; contrib — фаза 3 | Фаза 3 |
| TD-10 | Нет CHANGELOG, GitHub Actions | Фаза 5 | Фаза 5 |
| TD-12 | `ignore_missing_imports = true` в mypy | Ослабление strict; не ужесточать до матрицы extras | Фаза 5 / по необходимости |
| TD-13 | `AGENTS.md` в `.gitignore` | Намеренно локальный файл агента | Когда решим публиковать процесс |
| TD-14 | `Dockerfile.test` ставит pytest через pip, без testcontainers | Образ рассчитан на `DATABASE_URL` из compose | Фаза 5 CI |
| TD-15 | Coverage ~97%; недобитые ветки — defensive (`__model__ is None` после проверки, abstract `pass`, fallback driver conn) | Не опускали гейт 90 | по месту |
| TD-17 | Часть unit-тестов читает приватные `_rng` / `_worker_id` / `_data` | Дешёвые контракты на внутренности | по месту |
| TD-18 | Финальный `session.commit()` после последнего checkpoint — пустая транзакция | MINOR ревью фазы 2; поведение верное | Фаза 3 / по месту |
| TD-19 | `batch_size <= 0` не валидируется | MINOR ревью фазы 2 | Фаза 3 |
| TD-20 | `validate_write_options`: одно сообщение и на `<= 0`, и на отсутствие `commit=True` | MINOR ревью фазы 2 | Фаза 3 |
| TD-21 | `AsyncGenerator.save` трогает `_dry_run` / `_write_target` у обёрнутого `Generator` | MINOR ревью фазы 2; публичный хук не вводили | Фаза 3 |

## Закрыто в фазе 2

- TD-03 — `save()` не коммитит без `commit=True`; COPY на соединении сессии
- TD-04 — COPY escape + integration dirty round-trip и границы батчей
- TD-16 — `AsyncGenerator.save` / aio writers / `GenerationContext.session`:
  `AsyncSession` / `Session \| AsyncSession \| None` (не extra). Refrigerator
  по-прежнему sync — фаза 4 не разблокирована этим

## Закрыто в фазе 1

- TD-02, TD-05, TD-09, TD-11; `types.py` удалён

## Закрыто в фазе 0

- Сбор тестов, `core.py`, ruff/mypy/pre-commit, hybrid integration
