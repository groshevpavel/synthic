"""PostgreSQL text COPY encoding and sync writer."""

from __future__ import annotations

import io
import json
from collections.abc import Iterable, Sequence
from typing import Any

from sqlalchemy import Table
from sqlalchemy.orm import Session

from ..exceptions import SynthicError
from ..markers import NULL
from .base import iter_chunks, should_checkpoint


def escape_copy_text(value: str) -> str:
    return value.replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")


def format_copy_field(value: Any) -> str:
    if value is None or value is NULL:
        return "\\N"
    if isinstance(value, (dict, list)):
        value = json.dumps(value)
    return escape_copy_text(str(value))


def format_copy_row(values: Sequence[Any]) -> str:
    return "\t".join(format_copy_field(v) for v in values)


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
        try:
            for chunk in iter_chunks(models, batch_size=batch_size, commit=commit, checkpoint_every=checkpoint_every):
                buffer = io.StringIO()
                for model in chunk:
                    values = [getattr(model, col, None) for col in columns]
                    buffer.write(format_copy_row(values) + "\n")
                buffer.seek(0)
                cursor.copy_from(buffer, table.name, columns=list(columns), null="\\N")
                rows += len(chunk)
                batches += 1
                since_cp += len(chunk)
                if should_checkpoint(commit=commit, checkpoint_every=checkpoint_every, since_checkpoint=since_cp):
                    session.commit()
                    since_cp = 0
            if commit and since_cp > 0:
                session.commit()
        finally:
            cursor.close()
        return rows, batches
