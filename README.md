# Synthic

[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-41B5BE.svg)](https://docs.astral.sh/ruff/)

> **English** | [Русский](README.ru.md)

A high-performance synthetic data generator for PostgreSQL with support for complex relationships, streaming for millions of records, and bulk operations.

## Features

- **Declarative DSL**: Define data generation rules using Python type hints and decorators
- **Streaming Mode**: Handle millions of records with O(1) keyset pagination (no OFFSET overhead)
- **Bulk Operations**: Standard ORM, bulk insert, or PostgreSQL COPY protocol for maximum speed
- **Dependency Resolution**: Automatic topological sorting of field dependencies
- **Self-Referencing**: Generate tree structures (categories, org charts) with null probability
- **PostGIS Support**: Built-in support for Point, Polygon and other geometry types
- **Thread-Safe**: Concurrent generation with thread-local random state
- **Type Safe**: Full mypy strict mode compatibility

## Installation

```bash
pip install synthic
```

With PostgreSQL and PostGIS support:
```bash
pip install synthic[postgres]
```

## Quick Start

```python
from sqlalchemy import create_engine, Column, Integer, String
from sqlalchemy.orm import declarative_base, Session
from synthic import Generator, Refrigerator, field, self_reference

Base = declarative_base()
engine = create_engine("postgresql://user:pass@localhost/db")

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    name = Column(String)
    email = Column(String)

# Define data source (existing users for FK)
class UserRef(Refrigerator):
    id: User.id

# Define generator
class UserGen(Generator):
    __model__ = User

    @field(provider="name")
    name: str

    @field(depends_on=["name"])
    def email(self) -> str:
        return f"{self.name.lower().replace(' ', '.')}@example.com"

# Generate 1000 users using bulk insert
with Session(engine) as session:
    gen = UserGen(how_many=1000, session=session, seed=42)
    # save() only flush/execute; the caller owns the transaction
    result = gen.save(session, strategy="bulk", batch_size=100, commit=True)
    print(result.rows, result.batches, result.elapsed)
```

`save(..., commit=False)` (the default) never calls `session.commit()`. Pass `commit=True` to persist. Optional `checkpoint_every=N` issues intermediate commits and requires `commit=True`.

Async I/O uses the same generator class:

```python
from synthic import AsyncGenerator

await AsyncGenerator(UserGen(how_many=1000, seed=42)).save(async_session, strategy="copy")
```

## Architecture

The library uses **Strategy Pattern** to reduce cognitive complexity:

- `FieldStrategy` hierarchy for different generation types (Faker, SQL, JSON, Geo)
- `Refrigerator` with pluggable pagination (Memory vs Streaming)
- Topological sorting for dependency resolution

## Testing

One command runs **unit and integration** tests (`tests/unit` + `tests/integration`):

```bash
uv sync --all-extras --group dev
uv run --all-extras --group dev pytest tests
```

Integration tests use a **hybrid** database fixture (`tests/integration/conftest.py`):

- If `DATABASE_URL` is **unset**, pytest starts PostGIS via [testcontainers](https://testcontainers.com/) (Docker required) and tears it down at the end of the session.
- If `DATABASE_URL` is **set**, tests connect to that instance — docker-compose, a CI Postgres service, or a local database. No extra container.

```bash
# default: testcontainers
uv run --all-extras --group dev pytest tests

# reuse compose Postgres on port 5433
make docker-up
DATABASE_URL=postgresql://synthic_test:synthic_test@localhost:5433/synthic_test \
  uv run --all-extras --group dev pytest tests
```

`tests/unit` never requests the engine/session fixtures, so a unit-only run does not start Docker:

```bash
uv run --group dev pytest tests/unit
```

## License

MIT License - see [LICENSE](LICENSE) file.
