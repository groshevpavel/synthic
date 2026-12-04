"""One cursor. Memory and streaming only differ in how the next batch is read."""

from __future__ import annotations

from collections import deque
from collections.abc import Callable
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session
from sqlalchemy.sql import Select

from ..exceptions import (
    SynthicError,
    SynthicExhaustedError,
    SynthicRuntimeError,
)
from ..random import RandomSource
from .query import column_key


class RowCursor:
    def __init__(
        self,
        columns: list[Any],
        *,
        how_many: int = 100,
        session: Session | None = None,
        mode: str = "memory",
        batch_size: int = 10000,
        seed: int | None = None,
        worker_id: int = 0,
        query: Callable[[Select[Any]], Select[Any]] | None = None,
        unique: bool = False,
    ) -> None:
        self._session = session
        self._how_many = how_many
        self._mode = mode
        self._batch_size = batch_size
        self._query = query
        self._rng = RandomSource(seed, worker_id=worker_id)
        self._columns = list(columns)
        self._col_indexes = {
            column_key(column): index
            for index, column in enumerate(self._columns)
        }  # fmt: skip
        self._key_column = (
            column_key(self._columns[0]) if self._columns else None
        )
        self._key_attr = self._columns[0] if self._columns else None
        self._data: list[tuple[Any, ...]] = []
        self._available_indices: set[int] = set()
        self._last_key_value: Any | None = None
        self._exhausted = False
        self._buffer: deque[tuple[Any, ...]] = deque()
        self._fetched_count = 0
        self._unique_only = unique
        self._unique_keys: set[Any] = set()
        self._current: tuple[Any, ...] | None = None
        self._touched = False
        self._read_exhausted = False

    def load(self) -> None:
        if self._mode == "streaming":
            from .streaming import load_streaming

            load_streaming(self)
            return
        from .memory import load_memory

        load_memory(self)

    async def aload(self, session: AsyncSession) -> None:
        if self._mode == "streaming":
            from .aio.streaming import load_streaming

            await load_streaming(self, session)
            return
        from .aio.memory import load_memory

        await load_memory(self, session)

    def get_value(self, col_name: str) -> Any:
        self._touched = True
        current = self._current
        if current is None:
            if self._read_exhausted:
                raise SynthicExhaustedError("Stream exhausted")
            current = self.get_next()
        if col_name not in self._col_indexes:
            available = list(self._col_indexes.keys())
            raise SynthicError(
                f"Unknown column: {col_name}. Available: {available}"
            )

        return current[self._col_indexes[col_name]]

    def advance(self) -> None:
        if not self._touched:
            return

        self._touched = False
        try:
            self.get_next()
        except SynthicExhaustedError:
            self._current = None
            self._read_exhausted = True

    def get_next(self) -> tuple[Any, ...]:
        if self._mode == "memory":
            return self._get_next_memory()
        return self._get_next_streaming()

    def _get_next_memory(self) -> tuple[Any, ...]:
        if not self._data:
            raise SynthicRuntimeError("Data not loaded")

        if self._unique_only:
            if not self._available_indices:
                raise SynthicExhaustedError("All unique records used")
            index = self._rng.choice(list(self._available_indices))
            self._available_indices.remove(index)
            self._current = self._data[index]
        else:
            self._current = self._rng.choice(self._data)

        return self._current

    def _get_next_streaming(self) -> tuple[Any, ...]:
        if not self._buffer and not self._exhausted:
            from .streaming import fetch_batch

            fetch_batch(self)
        if not self._buffer:
            raise SynthicExhaustedError("Stream exhausted")

        if self._unique_only:
            return self._get_unique_streaming()

        self._current = self._buffer.popleft()
        return self._current

    def _get_unique_streaming(self) -> tuple[Any, ...]:
        from .streaming import fetch_batch

        attempts = 0
        while self._buffer or (not self._exhausted and fetch_batch(self)):
            if not self._buffer:
                break
            row = self._buffer.popleft()
            key_idx = self._col_indexes[self._require_key()]
            key_val = row[key_idx]
            if key_val not in self._unique_keys:
                self._unique_keys.add(key_val)
                self._current = row
                return row
            attempts += 1
            if attempts >= 100:
                raise SynthicExhaustedError(
                    f"Cannot find unique record after {attempts} attempts"
                )
        raise SynthicExhaustedError("No more unique records")

    def _require_key(self) -> str:
        if self._key_column is None:
            raise SynthicError("Key column required for streaming mode")

        return self._key_column

    def _require_session(self) -> Session:
        if self._session is None:
            raise SynthicRuntimeError("Database session not set")

        return self._session
