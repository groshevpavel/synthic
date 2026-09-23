"""Load a bounded result set, then pick rows in memory."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .query import as_tuples, base_select

if TYPE_CHECKING:
    from .base import RowCursor


def load_memory(cursor: RowCursor) -> None:
    session = cursor._require_session()
    query = base_select(cursor._columns, cursor._query).limit(cursor._how_many)
    cursor._data = as_tuples(session.execute(query))
    if cursor._unique_only:
        cursor._available_indices = set(range(len(cursor._data)))
