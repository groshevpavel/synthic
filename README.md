# Synthic

[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-41B5BE.svg)](https://docs.astral.sh/ruff/)

> **English** | [Русский](README.ru.md)

A high-performance synthetic data generator for PostgreSQL with support for complex relationships, streaming for millions of records, and bulk operations.

## Features

- **Declarative DSL**: Define data generation rules with `Annotated` fields
- **Streaming Mode**: Handle millions of records with O(1) keyset pagination (no OFFSET overhead)
- **Bulk Operations**: Standard ORM, bulk insert, or PostgreSQL COPY protocol for maximum speed
- **Dependency Resolution**: Automatic topological sorting of field dependencies
- **Self-Referencing**: Generate tree structures (categories, org charts) with null probability
- **PostGIS Support**: Built-in support for Point, Polygon and other geometry types
- **Thread-Safe**: Concurrent generation with thread-local random state
- **Type Safe**: Full mypy strict mode compatibility

## CLI (experimental)

`synthic codegen` reads mapped SQLAlchemy models and prints `Generator` classes. The command is experimental. It does not reflect a live database.

```bash
synthic codegen --models myapp.models --output generators.py
```

A bare `int`, `float`, `bool`, `str`, `datetime`, or `date` uses `pyint`, `pyfloat`, `pybool`, `word`, `date_time_this_year`, or `date`. Codegen writes that short form when the column is not nullable, not unique, and the provider was not guessed from the name. Nullable, unique, and guessed names stay in `Annotated`. Guessed Faker providers are marked `# TODO: review`. Review the file before running it. A foreign key pulls in the parent class from another module of the same registry. `--on-missing-parent warn` emits a plain field and a warning when that class is not imported; the default is an error. A single integer primary key is left for the database. Composite and non-integer primary keys are generated.

`synthic run` executes those classes in foreign-key order. It flushes only, unless you pass `--commit`. `--how-many` is one count for every generator in the file. `copy` needs a psycopg2 URL (`postgresql://...`), not `postgresql+asyncpg://`.

```bash
synthic run generators.py --database-url postgresql://user:pass@localhost/db --how-many 10 --strategy orm
```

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
from typing import Annotated

from sqlalchemy import Column, Integer, String, create_engine
from sqlalchemy.orm import Session, declarative_base
from synthic import Field, Generator, RowView, derived

Base = declarative_base()
engine = create_engine("postgresql://user:pass@localhost/db")

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    name = Column(String)
    email = Column(String)

class UserGen(Generator):
    __model__ = User
    name: Annotated[str, Field(provider="name")]

    @derived(depends_on=["name"])
    def email(self, row: RowView) -> str:
        return f"{row['name'].lower().replace(' ', '.')}@example.com"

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
await UserGen(how_many=1000, seed=42).save(async_session, strategy="copy")
```

Async streaming (`Ref(..., mode="streaming")`) preloads up to `how_many` rows before generation, so memory use is `O(how_many)`. For a large source, call sync `save()` in a thread.

## Architecture

The library uses **Strategy Pattern** to reduce cognitive complexity:

- `FieldStrategy` hierarchy for different generation types (Faker, SQL, JSON, Geo)
- `Ref(...)` reads existing rows (memory or keyset streaming) for foreign keys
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
