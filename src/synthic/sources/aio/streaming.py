"""Async keyset load. Pages are read before sync generation starts."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncSession

from ..query import as_tuples, validate_streaming_key
from ..streaming import _statement, absorb

if TYPE_CHECKING:
    from ..base import RowCursor


async def load_streaming(cursor: RowCursor, session: AsyncSession) -> None:
    if cursor._key_attr is None:
        cursor._require_key()
        return
    validate_streaming_key(cursor._key_attr)
    while not cursor._exhausted and cursor._fetched_count < cursor._how_many:
        rows = as_tuples(await session.execute(_statement(cursor)))
        if not absorb(cursor, rows):
            break
