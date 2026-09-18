"""Data source with streaming and memory modes."""
from __future__ import annotations

import logging
from collections import deque
from typing import (
    Any,
    Deque,
    Dict,
    List,
    Optional,
    Set,
    Tuple,
    Type,
    Union,
    get_type_hints,
)

from sqlalchemy import select
from sqlalchemy.orm import Session, scoped_session, InstrumentedAttribute
from sqlalchemy.sql import Select

from .exceptions import SynticError, SynticRuntimeError, SynticExhaustedError
from .random import ThreadSafeRandom

logger = logging.getLogger(__name__)
SessionType = Union[Session, scoped_session]


class Refrigerator:
    """Database data source with keyset pagination for performance."""

    def __init__(
        self,
        how_many: int = 100,
        session: Optional[SessionType] = None,
        mode: str = "memory",
        batch_size: int = 10000,
        seed: Optional[int] = None,
        key_column: Optional[str] = None,
    ) -> None:
        self._session = session
        self._how_many = how_many
        self._mode = mode
        self._batch_size = batch_size
        self._key_column = key_column
        self._rng = ThreadSafeRandom(seed)

        self._col_indexes: Dict[str, int] = {}
        self._columns: List[InstrumentedAttribute] = []
        self._data: List[Tuple[Any, ...]] = []
        self._available_indices: Set[int] = set()

        self._last_key_value: Optional[Any] = None
        self._exhausted: bool = False
        self._buffer: Deque[Tuple[Any, ...]] = deque()
        self._fetched_count: int = 0
        self._unique_only: bool = False
        self._unique_keys: Set[Any] = set()
        self._current: Optional[Tuple[Any, ...]] = None

    def with_session(self, session: SessionType) -> "Refrigerator":
        """Fluent API for session setting."""
        self._session = session
        return self

    def unique_only(self) -> "Refrigerator":
        """Enable unique-only mode."""
        self._unique_only = True
        return self

    def _get_columns(self) -> List[InstrumentedAttribute]:
        """Extract columns from type hints."""
        if self._columns:
            return self._columns

        hints = get_type_hints(self.__class__)
        columns = []

        for idx, (col_name, hint_type) in enumerate(hints.items()):
            if col_name.startswith("_"):
                continue

            col_attr = self._resolve_column_attr(col_name, hint_type)
            if col_attr is not None:
                columns.append(col_attr)
                self._col_indexes[col_name] = idx
                if self._key_column is None and getattr(col_attr, "primary_key", False):
                    self._key_column = col_name

        self._columns = columns
        return columns

    def _resolve_column_attr(
        self, 
        col_name: str, 
        hint_type: Any
    ) -> Optional[InstrumentedAttribute]:
        """Resolve column attribute from type hint."""
        if hasattr(hint_type, "key") and hasattr(hint_type, "class_"):
            return hint_type
        if hasattr(hint_type, "__table__"):
            return getattr(hint_type, col_name, None)
        return None

    def _build_base_query(self) -> Select:
        """Build base SQL query."""
        columns = self._get_columns()
        if not columns:
            raise SynticError(f"{self.__class__.__name__}: No columns defined")

        query = select(*columns)
        if hasattr(self, "__query__"):
            custom = getattr(self, "__query__")
            if callable(custom):
                query = custom(query)
        return query

    def load(self) -> "Refrigerator":
        """Load data based on mode."""
        if self._mode == "memory":
            return self._load_memory()
        return self._load_streaming()

    def _load_memory(self) -> "Refrigerator":
        """Load all data into memory."""
        query = self._build_base_query().limit(self._how_many)
        if self._session is None:
            raise SynticRuntimeError("Database session not set")

        result = self._session.execute(query)
        rows = result.all() if hasattr(result, "all") else result.fetchall()
        self._data = [tuple(row) for row in rows]

        if self._unique_only:
            self._available_indices = set(range(len(self._data)))

        logger.info(f"Loaded {len(self._data)} records into memory")
        return self

    def _load_streaming(self) -> "Refrigerator":
        """Initialize streaming with keyset pagination."""
        if self._session is None:
            raise SynticRuntimeError("Database session not set")

        self._get_columns()
        if self._key_column is None:
            raise SynticError("Key column required for streaming mode")

        self._fetch_streaming_batch()
        logger.info("Streaming mode initialized")
        return self

    def _fetch_streaming_batch(self) -> bool:
        """Fetch next batch using keyset pagination (O(1) performance)."""
        if self._exhausted:
            return False

        query = self._build_base_query()
        if self._last_key_value is not None:
            key_col = self._columns[self._col_indexes[self._key_column]]
            query = query.where(key_col > self._last_key_value)

        key_idx = self._col_indexes[self._key_column]
        query = query.order_by(self._columns[key_idx]).limit(self._batch_size)

        result = self._session.execute(query)
        rows = list(result) if hasattr(result, "__iter__") else result.fetchall()

        if not rows:
            self._exhausted = True
            return False

        self._last_key_value = rows[-1][key_idx]

        for row in rows:
            if self._fetched_count >= self._how_many:
                self._exhausted = True
                break
            self._buffer.append(tuple(row))
            self._fetched_count += 1

        return True

    def get_next(self) -> Tuple[Any, ...]:
        """Get next record."""
        if self._mode == "memory":
            return self._get_next_memory()
        return self._get_next_streaming()

    def _get_next_memory(self) -> Tuple[Any, ...]:
        """Get next from memory."""
        if not self._data:
            raise SynticRuntimeError("Data not loaded")

        if self._unique_only:
            if not self._available_indices:
                raise SynticExhaustedError("All unique records used")
            idx = self._rng.choice(list(self._available_indices))
            self._available_indices.remove(idx)
            self._current = self._data[idx]
        else:
            self._current = self._rng.choice(self._data)

        return self._current

    def _get_next_streaming(self) -> Tuple[Any, ...]:
        """Get next from stream."""
        if not self._buffer and not self._exhausted:
            self._fetch_streaming_batch()

        if not self._buffer:
            raise SynticExhaustedError("Stream exhausted")

        if self._unique_only:
            return self._get_unique_streaming()

        self._current = self._buffer.popleft()
        return self._current

    def _get_unique_streaming(self) -> Tuple[Any, ...]:
        """Get unique record from stream with deduplication."""
        attempts = 0
        max_attempts = 100

        while self._buffer or (not self._exhausted and self._fetch_streaming_batch()):
            if not self._buffer:
                break

            row = self._buffer.popleft()
            key_idx = self._col_indexes[self._key_column]
            key_val = row[key_idx]

            if key_val not in self._unique_keys:
                self._unique_keys.add(key_val)
                self._current = row
                return row

            attempts += 1
            if attempts >= max_attempts:
                raise SynticExhaustedError(f"Cannot find unique record after {max_attempts} attempts")

        raise SynticExhaustedError("No more unique records")

    def get_value(self, col_name: str) -> Any:
        """Get column value by name."""
        if self._current is None:
            self.get_next()

        if col_name not in self._col_indexes:
            available = list(self._col_indexes.keys())
            raise SynticError(f"Unknown column: {col_name}. Available: {available}")

        return self._current[self._col_indexes[col_name]]

    def __getattr__(self, col_name: str) -> Any:
        """Dynamic attribute access."""
        if col_name.startswith("_"):
            raise AttributeError(col_name)
        return self.get_value(col_name)
