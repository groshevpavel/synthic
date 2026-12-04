"""Async Core insert writer."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

from sqlalchemy import Table, insert
from sqlalchemy.ext.asyncio import AsyncSession

from ..base import iter_chunks, model_row, should_checkpoint


class AsyncBulkWriter:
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
        del columns
        rows = 0
        batches = 0
        since_cp = 0
        for chunk in iter_chunks(
            models,
            batch_size=batch_size,
            commit=commit,
            checkpoint_every=checkpoint_every,
        ):
            await session.execute(
                insert(table),
                [
                    model_row(model, table)
                    for model in chunk
                ],
            )  # fmt: skip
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
