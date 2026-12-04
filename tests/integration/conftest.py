"""Hybrid Postgres for integration tests.

Default: start PostGIS via testcontainers (needs a local Docker daemon).
Override: set DATABASE_URL to reuse docker-compose, CI service, or any
already-running PostgreSQL — the same test code, no second container.

Unit tests under tests/unit do not request these fixtures and never start
Docker. One command still runs everything: ``pytest tests/``.

Examples::

    uv run --all-extras --group dev pytest tests
    DATABASE_URL=postgresql://synthic_test:synthic_test@localhost:5433/synthic_test \\
        uv run --all-extras --group dev pytest tests
    make docker-up   # optional compose Postgres on 5433, then set DATABASE_URL
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator, Iterator
from typing import Any

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from tests.conftest import Base, User


def _asyncpg_url(url: str) -> str:
    if "+asyncpg" in url:
        return url
    sep = url.find("://")
    if sep == -1:
        return url
    return "postgresql+asyncpg://" + url[sep + 3 :]


_POSTGIS_IMAGE = "postgis/postgis:15-3.3"


@pytest.fixture(scope="session")
def pg_url() -> Iterator[str]:
    configured = os.environ.get("DATABASE_URL")
    if configured:
        yield configured
        return

    try:
        from testcontainers.community.postgres import PostgresContainer
    except ImportError:  # testcontainers < 4.15
        from testcontainers.postgres import PostgresContainer

    with PostgresContainer(_POSTGIS_IMAGE) as container:
        yield container.get_connection_url()


@pytest.fixture(scope="session")
def engine(pg_url: str) -> Iterator[Engine]:
    engine = create_engine(pg_url)
    with engine.begin() as connection:
        connection.execute(text("CREATE SCHEMA IF NOT EXISTS dm"))
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    session = Session(engine)
    yield session
    session.rollback()
    for table in reversed(Base.metadata.sorted_tables):
        session.execute(table.delete())
    session.commit()
    session.close()


@pytest.fixture
def sample_users(session: Session) -> list[User]:
    users = [
        User(name="Alice", email="alice@test.com", age=30),
        User(name="Bob", email="bob@test.com", age=31),
        User(name="Charlie", email="charlie@test.com", age=32),
    ]
    session.add_all(users)
    session.commit()
    return users


@pytest.fixture
def async_pg_url(pg_url: str) -> str:
    return _asyncpg_url(pg_url)


@pytest.fixture
async def async_session(
    engine: Engine, async_pg_url: str
) -> AsyncIterator[Any]:
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

    del engine
    aengine = create_async_engine(async_pg_url)
    session = AsyncSession(aengine)
    try:
        yield session
        await session.rollback()
        for table in reversed(Base.metadata.sorted_tables):
            await session.execute(table.delete())
        await session.commit()
    finally:
        await session.close()
        await aengine.dispose()
