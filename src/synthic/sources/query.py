"""Shared SELECT builders for memory and keyset cursors."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from sqlalchemy import select
from sqlalchemy.sql import Select

from ..exceptions import SynthicConfigError, SynthicError


def sa_column(attr: Any) -> Any:
    columns = getattr(getattr(attr, "property", None), "columns", None)
    if columns:
        return columns[0]
    return attr


def column_key(attr: Any) -> str:
    column = sa_column(attr)
    key = (
        getattr(attr, "key", None)
        or getattr(column, "key", None)
        or getattr(column, "name", None)
    )
    return str(key or "id")


def validate_streaming_key(attr: Any) -> None:
    column = sa_column(attr)
    name = column_key(attr)
    if getattr(column, "primary_key", False):
        return
    if getattr(column, "unique", False) and not getattr(
        column, "nullable", True
    ):
        return
    raise SynthicConfigError(
        f"Streaming key {name!r} must be unique and NOT NULL"
    )


def base_select(
    columns: list[Any], query_fn: Callable[[Select[Any]], Select[Any]] | None
) -> Select[Any]:
    if not columns:
        raise SynthicError("No columns defined")

    query = select(*columns)
    if query_fn is not None:
        query = query_fn(query)

    return query


def keyset_page(
    query: Select[Any], key_attr: Any, last: Any, batch_size: int
) -> Select[Any]:
    if last is not None:
        query = query.where(key_attr > last)

    return query.order_by(key_attr).limit(batch_size)


def as_tuples(result: Any) -> list[tuple[Any, ...]]:
    rows = result.all() if hasattr(result, "all") else result.fetchall()
    return [
        tuple(row)
        for row in rows
    ]  # fmt: skip
