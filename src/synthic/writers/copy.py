"""PostgreSQL text COPY encoding and sync writer."""

from __future__ import annotations

import io
import json
from collections.abc import Iterable, Sequence
from typing import Any

from sqlalchemy import ARRAY, Table
from sqlalchemy.orm import Session

from ..exceptions import SynthicError
from ..markers import NULL
from .base import iter_chunks, should_checkpoint


def escape_copy_text(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )


def quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def copy_relation(table: Table) -> str:
    """Schema-qualified name. psycopg2 ``copy_from`` quotes the whole argument,
    so a dotted name is one identifier; callers that need a schema use
    ``copy_expert`` with this value.
    """

    name = quote_ident(table.name)
    if table.schema:
        return f"{quote_ident(table.schema)}.{name}"

    return name


def format_copy_field(value: Any, column: Any | None = None) -> str:
    if value is None or value is NULL:
        return "\\N"

    column_type = getattr(column, "type", None)
    if isinstance(value, list) and isinstance(column_type, ARRAY):
        return "{" + ",".join(
            _array_element(item)
            for item in value
        ) + "}"  # fmt: skip

    if isinstance(value, (dict, list)):
        value = json.dumps(value)

    return escape_copy_text(str(value))


def _array_element(value: Any) -> str:
    if value is None or value is NULL:
        return "NULL"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)

    text = str(value).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{text}"'


def format_copy_row(
    values: Sequence[Any], columns: Sequence[Any] | None = None
) -> str:
    parts: list[str] = []
    for index, value in enumerate(values):
        column = None if columns is None else columns[index]
        parts.append(format_copy_field(value, column))

    return "\t".join(parts)


def session_dbapi_connection(session: Session) -> Any:
    sa_conn = session.connection()
    proxied = sa_conn.connection
    driver = getattr(proxied, "driver_connection", None)
    if driver is None:
        driver = getattr(proxied, "dbapi_connection", None)
    if driver is None:
        driver = proxied
    if driver is None:
        raise SynthicError("Session has no DBAPI connection for COPY")

    return driver


class CopyWriter:
    def write(
        self,
        session: Session,
        models: Iterable[Any],
        table: Table,
        *,
        batch_size: int,
        commit: bool,
        checkpoint_every: int | None,
        columns: Sequence[str],
    ) -> tuple[int, int]:
        cursor = session_dbapi_connection(session).cursor()
        rows = 0
        batches = 0
        since_cp = 0
        column_objects = [
            table.c[name]
            for name in columns
        ]  # fmt: skip

        try:
            for chunk in iter_chunks(
                models,
                batch_size=batch_size,
                commit=commit,
                checkpoint_every=checkpoint_every,
            ):
                buffer = io.StringIO()
                for model in chunk:
                    values = [
                        getattr(model, col, None)
                        for col in columns
                    ]  # fmt: skip
                    buffer.write(format_copy_row(values, column_objects) + "\n")
                buffer.seek(0)
                if table.schema:
                    listed = ", ".join(
                        quote_ident(name)
                        for name in columns
                    )  # fmt: skip
                    statement = f"COPY {copy_relation(table)} ({listed}) FROM STDIN WITH NULL AS '\\N'"
                    cursor.copy_expert(statement, buffer)
                else:
                    cursor.copy_from(
                        buffer, table.name, columns=list(columns), null="\\N"
                    )

                rows += len(chunk)
                batches += 1
                since_cp += len(chunk)
                if should_checkpoint(
                    commit=commit,
                    checkpoint_every=checkpoint_every,
                    since_checkpoint=since_cp,
                ):
                    session.commit()
                    since_cp = 0

            if commit and since_cp > 0:
                session.commit()
        finally:
            cursor.close()

        return rows, batches
