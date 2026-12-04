"""Private row cursors: keyset rules and advance-only-consumed."""

from __future__ import annotations

from collections import deque
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy import Column, String

from synthic.exceptions import (
    SynthicConfigError,
    SynthicError,
    SynthicExhaustedError,
    SynthicRuntimeError,
)
from synthic.sources.base import RowCursor
from synthic.sources.query import base_select, sa_column, validate_streaming_key
from synthic.sources.streaming import fetch_batch
from tests.conftest import User


def test_streaming_rejects_nullable_key() -> None:
    cursor = RowCursor(columns=[User.email], mode="streaming", session=Mock())
    with pytest.raises(SynthicConfigError, match="unique"):
        cursor.load()


def test_streaming_rejects_non_unique_key() -> None:
    cursor = RowCursor(columns=[User.name], mode="streaming", session=Mock())
    with pytest.raises(SynthicConfigError, match="unique"):
        cursor.load()


def test_memory_does_not_validate_key() -> None:
    session = Mock()
    session.execute.return_value.all.return_value = []
    cursor = RowCursor(
        columns=[User.email], mode="memory", session=session, how_many=1
    )
    cursor.load()
    assert cursor._data == []


def test_advance_skips_cursor_that_was_not_read() -> None:
    cursor = RowCursor(columns=[User.id], mode="memory", seed=1)
    cursor._data = [(1,), (2,), (3,)]
    cursor.advance()
    assert cursor._current is None
    cursor.get_value("id")
    assert cursor._current is not None
    cursor.advance()
    assert cursor._touched is False
    assert cursor._current is not None


def test_streaming_how_many_stops_exactly() -> None:
    session = Mock()
    pages = [[(1,), (2,)], [(3,), (4,)]]

    def execute(statement: object) -> Mock:
        del statement
        result = Mock()
        result.all.return_value = pages.pop(0) if pages else []
        return result

    session.execute.side_effect = execute
    cursor = RowCursor(
        columns=[User.id],
        mode="streaming",
        session=session,
        how_many=3,
        batch_size=2,
    )
    cursor.load()
    got = [cursor.get_next()[0] for _ in range(3)]
    assert got == [1, 2, 3]
    with pytest.raises(SynthicExhaustedError):
        cursor.get_next()


def test_streaming_empty_result_is_exhausted() -> None:
    session = Mock()
    session.execute.return_value.all.return_value = []
    cursor = RowCursor(
        columns=[User.id], mode="streaming", session=session, how_many=4
    )
    cursor.load()
    with pytest.raises(SynthicExhaustedError):
        cursor.get_next()


def test_unique_streaming_deduplicates() -> None:
    cursor = RowCursor(
        columns=[User.id], mode="streaming", how_many=10, unique=True
    )
    cursor._buffer = deque([(1,), (1,), (2,)])
    cursor._exhausted = True
    assert cursor.get_next() == (1,)
    assert cursor.get_next() == (2,)
    with pytest.raises(SynthicExhaustedError):
        cursor.get_next()


def test_exhausted_advance_fails_the_next_read() -> None:
    session = Mock()
    session.execute.return_value.all.return_value = [(1,)]
    cursor = RowCursor(
        columns=[User.id], mode="streaming", session=session, how_many=1
    )
    cursor.load()
    assert cursor.get_value("id") == 1
    cursor.advance()
    with pytest.raises(SynthicExhaustedError):
        cursor.get_value("id")


def test_query_helpers_cover_plain_columns() -> None:
    plain = Column("email", String, unique=True, nullable=False)
    assert sa_column(plain) is plain
    validate_streaming_key(plain)
    with pytest.raises(SynthicError, match="No columns"):
        base_select([], None)
    limited = base_select([User.id], lambda query: query.limit(2))
    assert "LIMIT" in str(limited).upper()


def test_streaming_without_a_key_raises() -> None:
    cursor = RowCursor(columns=[], mode="streaming", session=Mock())
    with pytest.raises(SynthicError, match="Key column"):
        cursor.load()


def test_fetch_batch_stops_when_exhausted() -> None:
    cursor = RowCursor(columns=[User.id], mode="streaming", session=Mock())
    cursor._exhausted = True
    assert fetch_batch(cursor) is False


def test_memory_get_next_requires_loaded_data() -> None:
    cursor = RowCursor(columns=[User.id], mode="memory")
    with pytest.raises(SynthicRuntimeError, match="not loaded"):
        cursor.get_next()


def test_unknown_column_names_the_available_ones() -> None:
    cursor = RowCursor(columns=[User.id], mode="memory", seed=1)
    cursor._data = [(1,)]
    with pytest.raises(SynthicError, match="Unknown column"):
        cursor.get_value("missing")


async def test_async_memory_unique_indexes_rows() -> None:
    session = AsyncMock()
    result = Mock()
    result.all.return_value = [(1,), (2,)]
    session.execute.return_value = result
    cursor = RowCursor(
        columns=[User.id], mode="memory", unique=True, how_many=10
    )
    await cursor.aload(session)
    assert cursor._data == [(1,), (2,)]
    assert cursor._available_indices == {0, 1}


async def test_async_streaming_without_a_key_raises() -> None:
    cursor = RowCursor(columns=[], mode="streaming")
    with pytest.raises(SynthicError, match="Key column"):
        await cursor.aload(AsyncMock())


async def test_async_streaming_skips_fetch_when_exhausted() -> None:
    session = AsyncMock()
    cursor = RowCursor(columns=[User.id], mode="streaming", how_many=1)
    cursor._exhausted = True
    await cursor.aload(session)
    session.execute.assert_not_called()


def test_memory_without_session_raises() -> None:
    cursor = RowCursor(columns=[User.id], mode="memory")
    with pytest.raises(SynthicRuntimeError):
        cursor.load()
