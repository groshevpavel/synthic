"""Private writer contracts and GenerationResult."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from sqlalchemy import Table
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from ..exceptions import SynthicConfigError


@dataclass(frozen=True)
class GenerationResult:
    """Outcome of one save() call."""

    rows: int
    batches: int
    strategy: str
    elapsed: float


@dataclass(frozen=True)
class WriteTarget:
    """Table and column names for one save()."""

    table: Table
    columns: tuple[str, ...]


class Writer(Protocol):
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
        """Persist models. Returns (rows, batches)."""


class AsyncWriter(Protocol):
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
        """Persist models on AsyncSession. Returns (rows, batches)."""


def validate_write_options(
    *, commit: bool, checkpoint_every: int | None, batch_size: int = 1000
) -> None:
    if batch_size <= 0:
        raise SynthicConfigError("batch_size must be a positive row count")
    if checkpoint_every is None:
        return
    if checkpoint_every <= 0:
        raise SynthicConfigError(
            "checkpoint_every must be a positive row count"
        )
    if not commit:
        raise SynthicConfigError("checkpoint_every requires commit=True")


def next_chunk_size(
    batch_size: int, checkpoint_every: int | None, since_checkpoint: int
) -> int:
    if checkpoint_every is None:
        return batch_size

    remaining = checkpoint_every - since_checkpoint
    return max(1, min(batch_size, remaining))


def iter_chunks(
    models: Iterable[Any],
    *,
    batch_size: int,
    commit: bool,
    checkpoint_every: int | None,
) -> Iterable[list[Any]]:
    effective_cp = checkpoint_every if commit else None
    chunk: list[Any] = []
    since = 0
    target = next_chunk_size(batch_size, effective_cp, since)
    for model in models:
        chunk.append(model)
        if len(chunk) >= target:
            yield list(chunk)
            since += len(chunk)
            if effective_cp is not None and since >= effective_cp:
                since = 0
            chunk = []
            target = next_chunk_size(batch_size, effective_cp, since)

    if chunk:
        yield chunk


def model_row(model: Any, table: Table) -> dict[str, Any]:
    row: dict[str, Any] = {}
    for col in table.columns:
        if not hasattr(model, col.name):
            continue
        value = getattr(model, col.name)
        if value is None and bool(getattr(col, "primary_key", False)):
            continue
        row[col.name] = value

    return row


def should_checkpoint(
    *, commit: bool, checkpoint_every: int | None, since_checkpoint: int
) -> bool:
    return bool(
        commit
        and checkpoint_every is not None
        and since_checkpoint >= checkpoint_every
    )
