"""Main generator class with topological sorting."""

from __future__ import annotations

import logging
import time
from collections.abc import Generator as TypingGenerator
from graphlib import TopologicalSorter
from typing import (
    Any,
    get_type_hints,
)

from sqlalchemy import Column
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from .context import GenerationContext
from .exceptions import SynthicDependencyError, SynthicError, SynthicExhaustedError
from .fields import FieldMeta
from .markers import NULL, FieldMode
from .random import RandomSource
from .refrigerator import Refrigerator
from .strategies import StrategyRegistry
from .writers.base import AsyncWriter, GenerationResult, Writer, validate_write_options

logger = logging.getLogger(__name__)


class Generator:
    """Synthetic data generator with dependency resolution."""

    __model__: type[Any] | None = None

    def __init__(
        self,
        how_many: int = 10,
        session: Session | AsyncSession | None = None,
        faker: Any | None = None,
        seed: int | None = None,
        dry_run: bool = False,
        worker_id: int = 0,
    ) -> None:
        self._how_many = how_many
        self._session = session
        self._seed = seed
        self._worker_id = worker_id
        self._dry_run = dry_run

        self._rng = RandomSource(seed, worker_id=worker_id)
        derived = None if seed is None else seed + worker_id

        from faker import Faker

        self._faker = faker or Faker()
        if derived is not None:
            self._faker.seed_instance(derived)

        self._values: dict[str, Any] = {}
        self._fields_meta: dict[str, FieldMeta] | None = None
        self._generation_order: list[str] | None = None
        self._strategy_registry = StrategyRegistry()
        self._context: GenerationContext | None = None
        self._generated_keys: dict[str, list[Any]] = {}

    def __enter__(self) -> Generator:
        return self

    def __exit__(self, *args: Any) -> None:
        """Cleanup resources."""
        pass

    def _get_fields_meta(self) -> dict[str, FieldMeta]:
        """Extract and sort field metadata."""
        if self._fields_meta is not None:
            return self._fields_meta

        meta: dict[str, FieldMeta] = {}
        cls = self.__class__
        hints = get_type_hints(cls)

        for name, hint in hints.items():
            if name.startswith("_") or name in ("__model__",):
                continue

            if isinstance(hint, type) and issubclass(hint, Refrigerator):
                meta[name] = FieldMeta(
                    name=name,
                    python_type=hint,
                    mode=FieldMode.REFRIGERATOR,
                    source=hint,
                )
            else:
                meta[name] = FieldMeta(name=name, python_type=hint)

        for name in dir(cls):
            if name.startswith("_"):
                continue

            attr = getattr(cls, name, None)
            if attr is not None and hasattr(attr, "__synthic_field__"):
                field_meta = attr.__synthic_field__
                from dataclasses import replace

                meta[name] = replace(field_meta, name=name)

        self._sort_fields(meta)
        self._fields_meta = meta
        return meta

    def _sort_fields(self, meta: dict[str, FieldMeta]) -> None:
        """Topological sort of fields based on dependencies."""
        graph = {name: set(field.depends_on) for name, field in meta.items()}

        try:
            ts = TopologicalSorter(graph)
            sorted_names = list(ts.static_order())
        except ValueError as e:
            raise SynthicDependencyError(f"Circular dependency: {e}")

        for name in meta:
            if name not in sorted_names:
                sorted_names.append(name)

        self._generation_order = sorted_names

    def _get_model_columns(self) -> dict[str, Column[Any]]:
        """Get SQLAlchemy model columns."""
        if self.__model__ is None:
            raise SynthicError("__model__ not defined")

        return {col.name: col for col in self.__model__.__table__.columns}

    def _ensure_context(self) -> GenerationContext:
        """Ensure generation context exists."""
        if self._context is None:
            derived = None if self._seed is None else self._seed + self._worker_id
            self._context = GenerationContext(
                session=self._session,
                random=self._rng,
                faker=self._faker,
                seed=derived,
                generated_values=self._generated_keys,
            )
        return self._context

    def _generate_field(self, name: str, meta: FieldMeta, column: Column[Any] | None) -> Any:
        """Generate single field value using appropriate strategy."""
        context = self._ensure_context()
        strategy = self._strategy_registry.get_strategy(meta, column)

        try:
            value = strategy.generate(meta, column, context)
            return value
        except Exception as e:
            logger.error(f"Error generating field {name}: {e}")
            raise

    def generate_row(self) -> dict[str, Any]:
        """Generate a single row with dependency resolution."""
        self._values = {}
        meta = self._get_fields_meta()
        model_cols = self._get_model_columns()

        for name in self._generation_order or []:
            if name not in model_cols:
                continue

            column = model_cols[name]
            field_meta = meta.get(name, FieldMeta(name=name))

            if not column.nullable and field_meta.nullable:
                from dataclasses import replace

                field_meta = replace(field_meta, nullable=False)

            value = self._generate_field(name, field_meta, column)
            self._values[name] = value

            if getattr(column, "primary_key", False):
                if name not in self._generated_keys:
                    self._generated_keys[name] = []
                if value is not NULL and value is not None:
                    self._generated_keys[name].append(value)

        self._advance_refrigerators()
        return self._values.copy()

    def _advance_refrigerators(self) -> None:
        """Advance all refrigerator cursors."""
        if self._context is None:
            return

        for ref in self._context.refrigerator_cache.values():
            try:
                ref.get_next()
            except SynthicExhaustedError:
                pass

    def generate_model(self) -> Any:
        """Generate SQLAlchemy model instance."""
        data = self.generate_row()

        if self.__model__ is None:
            raise SynthicError("__model__ not defined")

        clean_data = {k: v for k, v in data.items() if v is not NULL}

        if self._dry_run:
            logger.info(f"[DRY-RUN] {self.__model__.__name__}: {clean_data}")
            return type("MockModel", (), clean_data)()

        return self.__model__(**clean_data)

    def yield_models(self, count: int | None = None) -> TypingGenerator[Any, None, None]:
        """Lazy generator of models."""
        count = count or self._how_many
        for i in range(count):
            try:
                yield self.generate_model()
            except SynthicExhaustedError as e:
                logger.warning(f"Stopped at {i}/{count}: {e}")
                break

    def save(
        self,
        session: Session,
        count: int | None = None,
        strategy: str = "orm",
        batch_size: int = 1000,
        dry_run: bool = False,
        *,
        commit: bool = False,
        checkpoint_every: int | None = None,
    ) -> GenerationResult:
        """Persist generated rows. Does not commit unless ``commit=True``."""
        started = time.perf_counter()
        self._dry_run = dry_run or self._dry_run
        validate_write_options(commit=commit, checkpoint_every=checkpoint_every)

        if self._dry_run:
            rows = sum(1 for _ in self.yield_models(count))
            return GenerationResult(rows=rows, batches=0, strategy=strategy, elapsed=time.perf_counter() - started)

        writer = _sync_writer(strategy)
        table, columns = self._write_target()
        rows, batches = writer.write(
            session,
            self.yield_models(count),
            table,
            batch_size=batch_size,
            commit=commit,
            checkpoint_every=checkpoint_every,
            columns=columns,
        )
        return GenerationResult(
            rows=rows,
            batches=batches,
            strategy=strategy,
            elapsed=time.perf_counter() - started,
        )

    def _write_target(self) -> tuple[Any, list[str]]:
        model_cls = self.__model__
        if model_cls is None:
            raise SynthicError("__model__ not defined")
        table = model_cls.__table__
        generated = set(self._get_fields_meta())
        columns = [col.name for col in table.columns if col.name in generated or not col.primary_key]
        return table, columns


class AsyncGenerator:
    """Async I/O shell around a sync Generator instance."""

    def __init__(self, generator: Generator) -> None:
        self._generator = generator

    async def save(
        self,
        session: AsyncSession,
        count: int | None = None,
        strategy: str = "orm",
        batch_size: int = 1000,
        dry_run: bool = False,
        *,
        commit: bool = False,
        checkpoint_every: int | None = None,
    ) -> GenerationResult:
        started = time.perf_counter()
        gen = self._generator
        gen._dry_run = dry_run or gen._dry_run
        validate_write_options(commit=commit, checkpoint_every=checkpoint_every)

        if gen._dry_run:
            rows = sum(1 for _ in gen.yield_models(count))
            return GenerationResult(rows=rows, batches=0, strategy=strategy, elapsed=time.perf_counter() - started)

        writer = _async_writer(strategy)
        table, columns = gen._write_target()
        rows, batches = await writer.write(
            session,
            gen.yield_models(count),
            table,
            batch_size=batch_size,
            commit=commit,
            checkpoint_every=checkpoint_every,
            columns=columns,
        )
        return GenerationResult(
            rows=rows,
            batches=batches,
            strategy=strategy,
            elapsed=time.perf_counter() - started,
        )


def _sync_writer(strategy: str) -> Writer:
    if strategy == "orm":
        from .writers.orm import OrmWriter

        return OrmWriter()
    if strategy == "bulk":
        from .writers.bulk import BulkWriter

        return BulkWriter()
    if strategy == "copy":
        from .writers.copy import CopyWriter

        return CopyWriter()
    raise SynthicError(f"Unknown strategy: {strategy}")


def _async_writer(strategy: str) -> AsyncWriter:
    if strategy == "orm":
        from .writers.aio.orm import AsyncOrmWriter

        return AsyncOrmWriter()
    if strategy == "bulk":
        from .writers.aio.bulk import AsyncBulkWriter

        return AsyncBulkWriter()
    if strategy == "copy":
        from .writers.aio.copy import AsyncCopyWriter

        return AsyncCopyWriter()
    raise SynthicError(f"Unknown strategy: {strategy}")
