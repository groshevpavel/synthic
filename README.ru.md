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
from synthic import Generator, Refrigerator, field

class UserGen(Generator):
    __model__ = User

    @field(provider="name")
    name: str

# Генерация 1000 записей через bulk insert
gen = UserGen(how_many=1000, session=session)
gen.save(session, strategy="bulk")
```

## Лицензия

MIT License - см. файл [LICENSE](LICENSE).
