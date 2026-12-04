# Synthic

[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

> [English](README.md) | **Русский**

Высокопроизводительный генератор синтетических данных для PostgreSQL с поддержкой сложных связей, стриминга для миллионов записей и bulk-операций.

## Возможности

- **Декларативный DSL**: Определяйте правила генерации через type hints и декораторы
- **Streaming Mode**: Обработка миллионов записей с O(1) пагинацией (keyset, без OFFSET)
- **Bulk Operations**: Обычный ORM, bulk insert или PostgreSQL COPY protocol для максимальной скорости
- **Разрешение зависимостей**: Автоматическая топологическая сортировка полей
- **Self-referencing**: Генерация деревьев (категории, оргструктуры) с вероятностью NULL
- **PostGIS**: Встроенная поддержка Point, Polygon и других геометрий
- **Потокобезопасность**: Конкурентная генерация с thread-local состоянием random
- **Типобезопасность**: Полная совместимость с mypy strict mode

## CLI (experimental)

`synthic codegen` читает уже описанные SQLAlchemy-модели и печатает классы `Generator`. Команда экспериментальная. Живую БД она не отражает.

```bash
synthic codegen --models myapp.models --output generators.py
```

Голые `int`, `float`, `bool`, `str`, `datetime` и `date` означают `pyint`, `pyfloat`, `pybool`, `word`, `date_time_this_year` и `date`. Codegen пишет такую короткую форму, если колонка не nullable, не unique и провайдер не угадан по имени. Nullable, unique и угаданные имена остаются в `Annotated`. Угаданные провайдеры Faker помечены `# TODO: review`. Файл нужно просмотреть перед запуском. Внешний ключ подтягивает класс родителя из другого модуля того же реестра. `--on-missing-parent warn` оставляет обычное поле и предупреждение, если этот класс не импортирован; по умолчанию это ошибка. Единственный целочисленный первичный ключ остаётся базе. Составные и нечисловые первичные ключи генерируются.

`synthic run` исполняет эти классы в порядке внешних ключей. Без `--commit` только flush. `--how-many` — одно число на все генераторы в файле. `copy` требует URL psycopg2 (`postgresql://...`), не `postgresql+asyncpg://`.

```bash
synthic run generators.py --database-url postgresql://user:pass@localhost/db --how-many 10 --strategy orm
```

## Установка

```bash
pip install synthic
```

С поддержкой PostgreSQL и PostGIS:
```bash
pip install synthic[postgres]
```

## Быстрый старт

```python
from typing import Annotated

from synthic import Field, Generator, RowView, derived

class UserGen(Generator):
    __model__ = User
    name: Annotated[str, Field(provider="name")]

    @derived(depends_on=["name"])
    def email(self, row: RowView) -> str:
        return f"{row['name']}@example.com"

# Генерация 1000 записей через bulk insert
gen = UserGen(how_many=1000, session=session)
# save() только flush/execute; транзакцией владеет вызывающий
result = gen.save(session, strategy="bulk", commit=True)
```

По умолчанию `commit=False`. `checkpoint_every=N` — промежуточные commit, только вместе с `commit=True`.

Async: `await UserGen(...).save(async_session, strategy="copy")`. Async streaming предзагружает до `how_many` строк (`O(how_many)` памяти); большой источник — sync `save()` в потоке.

## Тесты

Одна команда гоняет **unit и integration** (`tests/unit` + `tests/integration`):

```bash
uv sync --all-extras --group dev
uv run --all-extras --group dev pytest tests
```

Integration-тесты берут Postgres через **hybrid**-фикстуру (`tests/integration/conftest.py`):

- Если `DATABASE_URL` **не задан**, pytest поднимает PostGIS через [testcontainers](https://testcontainers.com/) (нужен Docker) и гасит контейнер в конце сессии.
- Если `DATABASE_URL` **задан**, тесты ходят в этот инстанс — docker-compose, CI-сервис или локальная БД. Второй контейнер не стартует.

```bash
# по умолчанию: testcontainers
uv run --all-extras --group dev pytest tests

# переиспользовать compose Postgres на порту 5433
make docker-up
DATABASE_URL=postgresql://synthic_test:synthic_test@localhost:5433/synthic_test \
  uv run --all-extras --group dev pytest tests
```

`tests/unit` не запрашивает фикстуры engine/session, поэтому прогон только unit Docker не трогает:

```bash
uv run --group dev pytest tests/unit
```

## Лицензия

MIT License - см. файл [LICENSE](LICENSE).
