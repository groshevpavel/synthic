"""Async COPY on the AsyncSession connection (asyncpg)."""

from __future__ import annotations

import io
from collections.abc import Iterable, Sequence
from typing import Any

from sqlalchemy import Table, text
from sqlalchemy.ext.asyncio import AsyncSession

from ...exceptions import SynthicError
from ..base import iter_chunks, should_checkpoint
from ..copy import format_copy_row


async def _asyncpg_connection(session: AsyncSession) -> Any:
    # session.connection() alone does not start the asyncpg transaction;
    # COPY on driver_connection would then autocommit. A dummy execute
    # goes through the SA adapter so rollback/commit stay on this session.
    sa_conn = await session.connection()
    await sa_conn.execute(text("SELECT 1"))
    raw = await sa_conn.get_raw_connection()
    driver = getattr(raw, "driver_connection", None)
    if driver is None or not hasattr(driver, "copy_to_table"):
        raise SynthicError("COPY strategy requires an asyncpg connection")

    return driver


class AsyncCopyWriter:
    async def write(
        self,
        session: AsyncSession,
        models: Iterable[Any],
        table: Table,
        *,
        batch_size: int,
        commit: bool,
        checkpoint_every: int | None,
        columns: Sequence[str],
    ) -> tuple[int, int]:
        driver = await _asyncpg_connection(session)
        rows = 0
        batches = 0
        since_cp = 0
        col_list = list(columns)
        column_objects = [
            table.c[name]
            for name in col_list
        ]  # fmt: skip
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
                    for col in col_list
                ]  # fmt: skip
                buffer.write(format_copy_row(values, column_objects) + "\n")
            payload = io.BytesIO(buffer.getvalue().encode("utf-8"))
            await driver.copy_to_table(
                table.name,
                schema_name=table.schema,
                source=payload,
                columns=col_list,
                format="text",
            )
            rows += len(chunk)
            batches += 1
            since_cp += len(chunk)
            if should_checkpoint(
                commit=commit,
                checkpoint_every=checkpoint_every,
                since_checkpoint=since_cp,
            ):
                await session.commit()
                since_cp = 0

        if commit and since_cp > 0:
            await session.commit()

        return rows, batches
