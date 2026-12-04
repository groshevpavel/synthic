"""Keyset pages. The key is checked when the cursor loads."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .query import as_tuples, base_select, keyset_page, validate_streaming_key

if TYPE_CHECKING:
    from .base import RowCursor


def load_streaming(cursor: RowCursor) -> None:
    if cursor._key_attr is None:
        cursor._require_key()
        return

    validate_streaming_key(cursor._key_attr)
    cursor._require_session()
    fetch_batch(cursor)


def fetch_batch(cursor: RowCursor) -> bool:
    if cursor._exhausted:
        return False

    session = cursor._require_session()
    statement = _statement(cursor)
    return _absorb(cursor, as_tuples(session.execute(statement)))


def _statement(cursor: RowCursor) -> Any:
    query = base_select(cursor._columns, cursor._query)
    return keyset_page(
        query, cursor._key_attr, cursor._last_key_value, cursor._batch_size
    )


def absorb(cursor: RowCursor, rows: list[tuple[Any, ...]]) -> bool:
    return _absorb(cursor, rows)


def _absorb(cursor: RowCursor, rows: list[tuple[Any, ...]]) -> bool:
    if not rows:
        cursor._exhausted = True
        return False

    key_idx = cursor._col_indexes[cursor._require_key()]
    cursor._last_key_value = rows[-1][key_idx]
    for row in rows:
        if cursor._fetched_count >= cursor._how_many:
            cursor._exhausted = True
            break
        cursor._buffer.append(row)
        cursor._fetched_count += 1

    return True
