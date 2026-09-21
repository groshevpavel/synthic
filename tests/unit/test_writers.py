"""Writer dispatch, GenerationResult, and no-commit policy."""

from __future__ import annotations

from typing import get_type_hints
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from synthic import AsyncGenerator, GenerationResult, Generator, field
from synthic.exceptions import SynthicConfigError, SynthicError
from synthic.writers.base import model_row, next_chunk_size, validate_write_options
from tests.conftest import User


class _UserGen(Generator):
    __model__ = User

    @field(provider="name")
    def name(self) -> str:
        pass

    @field(provider="email")
    def email(self) -> str:
        pass

    @field(provider="pyint")
    def age(self) -> int:
        pass


def test_async_save_session_is_typed_as_async_session() -> None:
    hints = get_type_hints(AsyncGenerator.save)
    assert hints["session"] is AsyncSession


def test_generation_result_is_frozen() -> None:
    result = GenerationResult(rows=3, batches=1, strategy="orm", elapsed=0.01)
    assert result.rows == 3
    assert result.batches == 1
    assert result.strategy == "orm"
    assert result.elapsed == 0.01
    with pytest.raises(AttributeError):
        result.rows = 0  # type: ignore[misc]


def test_checkpoint_without_commit_raises() -> None:
    with pytest.raises(SynthicConfigError, match="commit=True"):
        validate_write_options(commit=False, checkpoint_every=10)


def test_checkpoint_non_positive_raises() -> None:
    with pytest.raises(SynthicConfigError):
        validate_write_options(commit=True, checkpoint_every=0)
    with pytest.raises(SynthicConfigError):
        validate_write_options(commit=True, checkpoint_every=-1)


def test_checkpoint_none_ok() -> None:
    validate_write_options(commit=False, checkpoint_every=None)
    validate_write_options(commit=True, checkpoint_every=None)


def test_next_chunk_respects_checkpoint() -> None:
    assert next_chunk_size(100, None, 0) == 100
    assert next_chunk_size(100, 50, 0) == 50
    assert next_chunk_size(100, 50, 40) == 10


def test_dry_run_save_returns_result_without_writes() -> None:
    session = Mock()
    result = _UserGen(how_many=4, seed=1).save(session, dry_run=True)
    assert isinstance(result, GenerationResult)
    assert result.rows == 4
    assert result.batches == 0
    assert result.strategy == "orm"
    assert result.elapsed >= 0
    session.commit.assert_not_called()
    session.execute.assert_not_called()
    session.flush.assert_not_called()


def test_save_unknown_strategy_raises() -> None:
    with pytest.raises(SynthicError, match="Unknown strategy"):
        _UserGen(how_many=1).save(Mock(), strategy="nope")


def test_save_orm_does_not_commit_by_default() -> None:
    session = Mock()
    result = _UserGen(how_many=3, seed=2).save(session, strategy="orm")
    assert result.rows == 3
    assert result.strategy == "orm"
    assert session.add.call_count == 3
    session.flush.assert_called()
    session.commit.assert_not_called()


def test_save_orm_commit_true_commits() -> None:
    session = Mock()
    result = _UserGen(how_many=2, seed=3).save(session, strategy="orm", commit=True)
    assert result.rows == 2
    session.commit.assert_called()


def test_save_checkpoint_without_commit_raises() -> None:
    with pytest.raises(SynthicConfigError):
        _UserGen(how_many=1, seed=1).save(Mock(), checkpoint_every=1)


def test_save_orm_checkpoint_commits_each_chunk() -> None:
    session = Mock()
    result = _UserGen(how_many=4, seed=4).save(session, strategy="orm", batch_size=10, commit=True, checkpoint_every=2)
    assert result.rows == 4
    assert result.batches == 2
    assert session.commit.call_count >= 2


def test_async_generator_wraps_instance() -> None:
    gen = _UserGen(how_many=1, seed=1)
    wrapper = AsyncGenerator(gen)
    assert wrapper._generator is gen


def test_model_row_skips_missing_and_none_pk() -> None:
    table = User.__table__
    row = model_row(User(name="n", email="e@x.y", age=1), table)
    assert "id" not in row
    assert row["name"] == "n"


def test_save_bulk_checkpoint_commits() -> None:
    session = Mock()
    result = _UserGen(how_many=4, seed=15).save(
        session, strategy="bulk", batch_size=10, commit=True, checkpoint_every=2
    )
    assert result.rows == 4
    assert session.commit.call_count >= 2


def test_save_bulk_does_not_commit_by_default() -> None:
    session = Mock()
    result = _UserGen(how_many=3, seed=5).save(session, strategy="bulk", batch_size=2)
    assert result.rows == 3
    assert result.batches == 2
    assert session.execute.call_count == 2
    session.commit.assert_not_called()


def test_save_without_model_raises() -> None:
    with pytest.raises(SynthicError, match="__model__"):
        Generator(how_many=1).save(Mock(), strategy="orm")


def test_copy_driver_fallbacks_and_checkpoint() -> None:
    session = Mock()
    cursor = Mock()
    driver = Mock()
    driver.cursor.return_value = cursor
    proxied = Mock(spec=["dbapi_connection"])
    proxied.dbapi_connection = driver
    sa_conn = Mock()
    sa_conn.connection = proxied
    session.connection.return_value = sa_conn

    result = _UserGen(how_many=4, seed=11).save(
        session, strategy="copy", batch_size=10, commit=True, checkpoint_every=2
    )
    assert result.rows == 4
    assert session.commit.call_count >= 2


def test_save_copy_uses_session_connection_and_does_not_commit() -> None:
    session = Mock()
    cursor = Mock()
    driver = Mock()
    driver.cursor.return_value = cursor
    proxied = Mock()
    proxied.driver_connection = driver
    sa_conn = Mock()
    sa_conn.connection = proxied
    session.connection.return_value = sa_conn

    result = _UserGen(how_many=2, seed=6).save(session, strategy="copy", batch_size=10)
    assert result.rows == 2
    assert result.strategy == "copy"
    cursor.copy_from.assert_called()
    cursor.close.assert_called_once()
    session.commit.assert_not_called()
    driver.close.assert_not_called()


@pytest.mark.asyncio
async def test_async_save_orm_does_not_commit() -> None:
    session = AsyncMock()
    session.add = Mock()
    result = await AsyncGenerator(_UserGen(how_many=2, seed=7)).save(session, strategy="orm")
    assert result.rows == 2
    session.flush.assert_awaited()
    session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_async_dry_run_returns_rows() -> None:
    session = AsyncMock()
    result = await AsyncGenerator(_UserGen(how_many=3, seed=8)).save(session, dry_run=True)
    assert result.rows == 3
    assert result.batches == 0
    session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_async_unknown_strategy_raises() -> None:
    with pytest.raises(SynthicError, match="Unknown strategy"):
        await AsyncGenerator(_UserGen(how_many=1, seed=1)).save(AsyncMock(), strategy="nope")


@pytest.mark.asyncio
async def test_async_save_bulk_does_not_commit() -> None:
    session = AsyncMock()
    result = await AsyncGenerator(_UserGen(how_many=2, seed=9)).save(session, strategy="bulk")
    assert result.rows == 2
    session.execute.assert_awaited()
    session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_async_save_copy_uses_session_connection() -> None:
    driver = AsyncMock()
    raw = Mock()
    raw.driver_connection = driver
    sa_conn = AsyncMock()
    sa_conn.get_raw_connection = AsyncMock(return_value=raw)
    session = AsyncMock()
    session.connection = AsyncMock(return_value=sa_conn)

    result = await AsyncGenerator(_UserGen(how_many=2, seed=10)).save(session, strategy="copy")
    assert result.rows == 2
    driver.copy_to_table.assert_awaited()
    session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_async_copy_requires_asyncpg() -> None:
    raw = Mock()
    raw.driver_connection = object()
    sa_conn = AsyncMock()
    sa_conn.get_raw_connection = AsyncMock(return_value=raw)
    session = AsyncMock()
    session.connection = AsyncMock(return_value=sa_conn)
    with pytest.raises(SynthicError, match="asyncpg"):
        await AsyncGenerator(_UserGen(how_many=1, seed=1)).save(session, strategy="copy")


@pytest.mark.asyncio
async def test_async_orm_and_bulk_checkpoint() -> None:
    session = AsyncMock()
    session.add = Mock()
    orm = await AsyncGenerator(_UserGen(how_many=4, seed=16)).save(
        session, strategy="orm", commit=True, checkpoint_every=2
    )
    assert orm.rows == 4
    assert session.commit.await_count >= 2

    session = AsyncMock()
    bulk = await AsyncGenerator(_UserGen(how_many=4, seed=17)).save(
        session, strategy="bulk", commit=True, checkpoint_every=2
    )
    assert bulk.rows == 4
    assert session.commit.await_count >= 2


@pytest.mark.asyncio
async def test_async_copy_checkpoint() -> None:
    driver = AsyncMock()
    raw = Mock()
    raw.driver_connection = driver
    sa_conn = AsyncMock()
    sa_conn.get_raw_connection = AsyncMock(return_value=raw)
    session = AsyncMock()
    session.connection = AsyncMock(return_value=sa_conn)
    result = await AsyncGenerator(_UserGen(how_many=4, seed=18)).save(
        session, strategy="copy", commit=True, checkpoint_every=2
    )
    assert result.rows == 4
    assert session.commit.await_count >= 2


@pytest.mark.asyncio
async def test_async_checkpoint_without_commit_raises() -> None:
    with pytest.raises(SynthicConfigError):
        await AsyncGenerator(_UserGen(how_many=1, seed=1)).save(AsyncMock(), checkpoint_every=1)
