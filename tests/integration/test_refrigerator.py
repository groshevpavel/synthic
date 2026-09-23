"""Cursor integration against real PostgreSQL."""

import pytest

from synthic.exceptions import SynthicExhaustedError
from synthic.sources.base import RowCursor
from tests.conftest import User


def _users(
    session,
    how_many: int,
    mode: str,
    *,
    unique: bool = False,
    seed: int | None = None,
    batch_size: int = 10000,
) -> RowCursor:
    cursor = RowCursor(
        columns=[User.id, User.name, User.email],
        how_many=how_many,
        session=session,
        mode=mode,
        unique=unique,
        seed=seed,
        batch_size=batch_size,
    )
    cursor.load()
    return cursor


class TestMemory:
    def test_basic_load(self, session, sample_users):
        cursor = _users(session, 10, "memory")
        assert len(cursor._data) == 3
        assert cursor.get_value("name") in {"Alice", "Bob", "Charlie"}

    def test_unique_only(self, session, sample_users):
        cursor = _users(session, 10, "memory", unique=True)
        names = set()
        for _ in range(3):
            names.add(cursor.get_value("name"))
            cursor.advance()
        assert names == {"Alice", "Bob", "Charlie"}
        with pytest.raises(SynthicExhaustedError):
            cursor.get_value("name")

    def test_random_seed_consistency(self, session, sample_users):
        first = _users(session, 10, "memory", seed=123).get_value("name")
        second = _users(session, 10, "memory", seed=123).get_value("name")
        assert first == second


class TestStreaming:
    def test_streaming_basic(self, session, sample_users):
        cursor = _users(session, 2, "streaming", batch_size=1)
        rows = [cursor.get_next() for _ in range(2)]
        assert len(rows) == 2

    def test_streaming_exhaustion(self, session, sample_users):
        cursor = _users(session, 10, "streaming")
        for _ in range(3):
            cursor.get_next()
        with pytest.raises(SynthicExhaustedError):
            cursor.get_next()

    def test_how_many_boundary(self, session, sample_users):
        cursor = _users(session, 2, "streaming", batch_size=1)
        assert cursor.get_next()
        assert cursor.get_next()
        with pytest.raises(SynthicExhaustedError):
            cursor.get_next()
