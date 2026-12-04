"""COPY array literals, schema-qualified COPY, and async date values."""

from datetime import date
from typing import Annotated

from sqlalchemy import select

from synthic import Field, Generator
from tests.conftest import DmNote


class _NoteGen(Generator):
    __model__ = DmNote

    tags: Annotated[list, Field(array_length=3)]
    born: Annotated[date, Field(provider="date")]


def test_copy_roundtrip_array_on_schema(session) -> None:
    result = _NoteGen(how_many=2, seed=1).save(
        session, strategy="copy", commit=True
    )
    assert result.rows == 2
    rows = session.query(DmNote).all()
    assert len(rows) == 2
    assert all(
        isinstance(row.tags, list) and len(row.tags) == 3 for row in rows
    )
    assert all(isinstance(row.born, date) for row in rows)


async def test_async_orm_saves_date_column(async_session) -> None:
    result = await _NoteGen(how_many=2, seed=1).save(
        async_session, strategy="orm", commit=True
    )
    assert result.rows == 2
    rows = (await async_session.scalars(select(DmNote))).all()
    assert len(rows) == 2
    assert all(isinstance(row.born, date) for row in rows)
    assert all(
        isinstance(row.tags, list) and len(row.tags) == 3 for row in rows
    )
