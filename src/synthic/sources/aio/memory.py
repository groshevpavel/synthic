"""Async memory load. The cursor logic stays in RowCursor."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncSession

from ..query import as_tuples, base_select

if TYPE_CHECKING:
    from ..base import RowCursor


async def load_memory(cursor: RowCursor, session: AsyncSession) -> None:
    query = base_select(cursor._columns, cursor._query).limit(cursor._how_many)
    cursor._data = as_tuples(await session.execute(query))
    if cursor._unique_only:
        cursor._available_indices = set(range(len(cursor._data)))
