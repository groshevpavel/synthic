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
    gen.save(session, strategy="bulk", batch_size=100)
```

## Architecture

The library uses **Strategy Pattern** to reduce cognitive complexity:

- `FieldStrategy` hierarchy for different generation types (Faker, SQL, JSON, Geo)
- `Refrigerator` with pluggable pagination (Memory vs Streaming)
- Topological sorting for dependency resolution

## Testing

Run tests with PostgreSQL in Docker:

```bash
docker-compose up --build test
```

Or locally with pytest:

```bash
pytest --cov=synthic --cov-report=term-missing
```

## License

MIT License - see [LICENSE](LICENSE) file.
