# TECHDEBT.md — synthic

Находки вне текущей фазы. Не чинить молча: либо следующая фаза по плану, либо OK владельца.

## Открыто

| ID | Что | Почему оставили | Куда |
|---|---|---|---|
| TD-01 | `requires-python >= 3.9`, `sqlalchemy>=1.4`, ruff `target-version = py39`, shim `typing-extensions` | Матрица версий — фаза 5. `mypy python_version` уже 3.10 | Фаза 5 |
| TD-10 | Нет CHANGELOG, GitHub Actions | Фаза 5 | Фаза 5 |
| TD-12 | `ignore_missing_imports = true` в mypy | Ослабление strict; не ужесточать до матрицы extras | Фаза 5 / по необходимости |
| TD-13 | `AGENTS.md` в `.gitignore` | Намеренно локальный файл агента | Когда решим публиковать процесс |
| TD-14 | `Dockerfile.test` ставит pytest через pip, без testcontainers | Образ рассчитан на `DATABASE_URL` из compose | Фаза 5 CI |
| TD-15 | Coverage ~97%; недобитые ветки — defensive (`__model__ is None` после проверки, abstract `pass`, fallback driver conn) | Не опускали гейт 90 | по месту |
| TD-17 | Часть unit-тестов читает приватные `_rng` / `_worker_id` / `_data` | Дешёвые контракты на внутренности | по месту |
| TD-25 | `register_strategy` пишет в процессный список без unregister | MINOR ревью фазы 3; тест `zzz_custom` узкий, но состояние течёт | фаза 4 / по месту |
| TD-26 | `CallableStrategy` проверяет `getattr(context, "row")`, хотя поле есть всегда | INFO ревью фазы 3 | по месту |
| TD-27 | Self-ref fallback на `meta.name`, если `pk_name` не строка: схема такой класс уже отклоняет | INFO ревью фазы 3; остаётся для прямого вызова стратегии в unit-тестах | по месту |
| TD-28 | `python_type` у кастомного TypeDecorator может бросить `NotImplementedError` | INFO ревью фазы 3, edge case | по месту |
| TD-29 | `generate_row` пишет в `_values` и `context.row` — это один dict | INFO ревью фазы 3, поведение верное | по месту |
| TD-30 | `generate_row()` / `generate_model()` с `AsyncSession` на генераторе, но без `save()`, не предзагружает `Ref`: sync-путь отбрасывает async-сессию | INFO ревью фазы 4; рабочий путь — `await gen.save(async_session)` | по месту |
| TD-31 | Два async-входа: overload `Generator.save(AsyncSession)` и обёртка `AsyncGenerator` | Кандидат на deprecation `AsyncGenerator` в фазе 5 | Фаза 5, решение владельца |

## Закрыто в фазе 4

- TD-06 — `sources/` (`RowCursor`, memory/streaming, aio); `how_many` из `Ref`; advance только прочитанных курсоров; `await Generator.save(AsyncSession)`; подкласс `Refrigerator` и `field(source=)` удалены

## Закрыто в фазе 3

- TD-07 — `ValueStrategy` Protocol + `register_strategy()`
- TD-08 — стратегии GEO / JSON_BUILDER / ARRAY
- TD-18 — финальный commit только если после checkpoint остались строки
- TD-19 — `batch_size <= 0` → `SynthicConfigError`
- TD-20 — разные сообщения для `checkpoint_every <= 0` и для отсутствия `commit=True`
- TD-21 — `prepare_save` / `write_target`; `AsyncGenerator` не пишет в `_dry_run` и не зовёт `_write_target`
- TD-22 — `@derived` вызывает тело; `@field` без provider/source/geo/json → `SynthicConfigError`
- TD-23 — голая аннотация `age: int` генерирует int
- TD-24 — README Quick Start на Annotated-DSL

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
