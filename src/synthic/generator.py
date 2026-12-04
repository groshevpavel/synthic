"""Main generator class with topological sorting."""

from __future__ import annotations

import logging
import time
from collections.abc import Coroutine
from collections.abc import Generator as TypingGenerator
from typing import Any, overload

from sqlalchemy import Column
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from .context import GenerationContext
from .exceptions import SynthicError, SynthicExhaustedError
from .fields import FieldMeta
from .markers import NULL, FieldMode
from .random import RandomSource
from .schema import GeneratorSchema, build_schema
from .strategies import StrategyRegistry
from .writers.base import (
    AsyncWriter,
    GenerationResult,
    Writer,
    WriteTarget,
    validate_write_options,
)

logger = logging.getLogger(__name__)


class Generator:
    """Synthetic data generator with dependency resolution."""

    __model__: type[Any] | None = None
    __synthic_schema__: GeneratorSchema = GeneratorSchema.empty()

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        cls.__synthic_schema__ = build_schema(cls)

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
        schema = self.__class__.__synthic_schema__
        self._fields_meta: dict[str, FieldMeta] | None = schema.fields
        self._generation_order: list[str] | None = list(schema.order)
        self._pk_name = schema.pk_name
        self._strategy_registry = StrategyRegistry()
        self._context: GenerationContext | None = None
        self._generated_keys: dict[str, list[Any]] = {}

    def __enter__(self) -> Generator:
        return self

    def __exit__(self, *args: Any) -> None:
        """Cleanup resources."""

        pass

    def _get_fields_meta(self) -> dict[str, FieldMeta]:
        if self._fields_meta is None:
            schema = self.__class__.__synthic_schema__
            self._fields_meta = schema.fields
            self._generation_order = list(schema.order)

        return self._fields_meta

    def _get_model_columns(self) -> dict[str, Column[Any]]:
        """Get SQLAlchemy model columns."""

        if self.__model__ is None:
            raise SynthicError("__model__ not defined")

        return {
            col.name: col
            for col in self.__model__.__table__.columns
        }  # fmt: skip

    def _ensure_context(self) -> GenerationContext:
        """Ensure generation context exists."""

        if self._context is None:
            derived = (
                None if self._seed is None else self._seed + self._worker_id
            )
            self._context = GenerationContext(
                session=self._session,
                random=self._rng,
                faker=self._faker,
                seed=derived,
                generated_values=self._generated_keys,
            )
            self._context.owner = self
            self._context.pk_name = self._pk_name

        return self._context

    def _generate_field(
        self, name: str, meta: FieldMeta, column: Column[Any] | None
    ) -> Any:
        """Generate single field value using appropriate strategy."""

        context = self._ensure_context()
        if (
            meta.mode is not FieldMode.SELF_REF
            and meta.nullable
            and meta.null_probability > 0
        ):
            if context.random.random() < meta.null_probability:
                return NULL

        strategy = self._strategy_registry.get_strategy(meta, column)

        try:
            value = strategy.generate(meta, column, context)
            return value
        except Exception as e:
            logger.error(f"Error generating field {name}: {e}")
            raise

    def generate_row(self) -> dict[str, Any]:
        """Generate a single row with dependency resolution."""

        meta = self._get_fields_meta()
        context = self._ensure_context()
        self._values = {}
        context.row = self._values
        model_cols = self._get_model_columns()

        pending_keys: list[tuple[str, Any]] = []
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
            if value is NULL:
                context.row[name] = None
            else:
                context.row[name] = value

            if (
                getattr(column, "primary_key", False)
                and value is not NULL
                and value is not None
            ):
                pending_keys.append((name, value))

        for name, value in pending_keys:
            self._generated_keys.setdefault(name, []).append(value)

        self._advance_refrigerators()

        return self._values.copy()

    def _advance_refrigerators(self) -> None:
        """Advance all refrigerator cursors."""

        if self._context is None:
            return

        for ref in self._context.refrigerator_cache.values():
            ref.advance()

    def generate_model(self) -> Any:
        """Generate SQLAlchemy model instance."""

        data = self.generate_row()

        if self.__model__ is None:
            raise SynthicError("__model__ not defined")

        clean_data = {
            k: v
            for k, v in data.items()
            if v is not NULL
        }  # fmt: skip

        if self._dry_run:
            logger.info(f"[DRY-RUN] {self.__model__.__name__}: {clean_data}")
            return type("MockModel", (), clean_data)()

        return self.__model__(**clean_data)

    def yield_models(
        self, count: int | None = None
    ) -> TypingGenerator[Any, None, None]:
        """Lazy generator of models."""

        count = count or self._how_many
        for i in range(count):
            try:
                yield self.generate_model()
            except SynthicExhaustedError as e:
                logger.warning(f"Stopped at {i}/{count}: {e}")
                break

    @overload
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
    ) -> GenerationResult: ...

    @overload
    def save(
        self,
        session: AsyncSession,
        count: int | None = None,
        strategy: str = "orm",
        batch_size: int = 1000,
        dry_run: bool = False,
        *,
        commit: bool = False,
        checkpoint_every: int | None = None,
    ) -> Coroutine[Any, Any, GenerationResult]: ...

    def save(
        self,
        session: Session | AsyncSession,
        count: int | None = None,
        strategy: str = "orm",
        batch_size: int = 1000,
        dry_run: bool = False,
        *,
        commit: bool = False,
        checkpoint_every: int | None = None,
    ) -> GenerationResult | Coroutine[Any, Any, GenerationResult]:
        """Persist generated rows. Does not commit unless ``commit=True``.

        An ``AsyncSession`` returns a coroutine: ``await gen.save(async_session)``.
        """

        if isinstance(session, AsyncSession):
            return self._save_async(
                session,
                count=count,
                strategy=strategy,
                batch_size=batch_size,
                dry_run=dry_run,
                commit=commit,
                checkpoint_every=checkpoint_every,
            )

        return self._save_sync(
            session,
            count=count,
            strategy=strategy,
            batch_size=batch_size,
            dry_run=dry_run,
            commit=commit,
            checkpoint_every=checkpoint_every,
        )

    def _save_sync(
        self,
        session: Session,
        *,
        count: int | None,
        strategy: str,
        batch_size: int,
        dry_run: bool,
        commit: bool,
        checkpoint_every: int | None,
    ) -> GenerationResult:
        started = time.perf_counter()
        bind_run_session(self, session)
        prepare_save(self, dry_run=dry_run)
        validate_write_options(
            commit=commit,
            checkpoint_every=checkpoint_every,
            batch_size=batch_size,
        )

        if self._dry_run:
            rows = sum(
                1
                for _ in self.yield_models(count)
            )  # fmt: skip
            return GenerationResult(
                rows=rows,
                batches=0,
                strategy=strategy,
                elapsed=time.perf_counter() - started,
            )

        writer = _sync_writer(strategy)
        target = write_target(self)
        rows, batches = writer.write(
            session,
            self.yield_models(count),
            target.table,
            batch_size=batch_size,
            commit=commit,
            checkpoint_every=checkpoint_every,
            columns=target.columns,
        )

        return GenerationResult(
            rows=rows,
            batches=batches,
            strategy=strategy,
            elapsed=time.perf_counter() - started,
        )

    async def _save_async(
        self,
        session: AsyncSession,
        *,
        count: int | None,
        strategy: str,
        batch_size: int,
        dry_run: bool,
        commit: bool,
        checkpoint_every: int | None,
    ) -> GenerationResult:
        from .strategies.reference import preload_refs

        started = time.perf_counter()
        bind_run_session(self, session)
        prepare_save(self, dry_run=dry_run)
        validate_write_options(
            commit=commit,
            checkpoint_every=checkpoint_every,
            batch_size=batch_size,
        )
        await preload_refs(self, session)

        if self._dry_run:
            rows = sum(
                1
                for _ in self.yield_models(count)
            )  # fmt: skip
            return GenerationResult(
                rows=rows,
                batches=0,
                strategy=strategy,
                elapsed=time.perf_counter() - started,
            )

        writer = _async_writer(strategy)
        target = write_target(self)
        rows, batches = await writer.write(
            session,
            self.yield_models(count),
            target.table,
            batch_size=batch_size,
            commit=commit,
            checkpoint_every=checkpoint_every,
            columns=target.columns,
        )

        return GenerationResult(
            rows=rows,
            batches=batches,
            strategy=strategy,
            elapsed=time.perf_counter() - started,
        )

    def _write_target(self) -> WriteTarget:
        model_cls = self.__model__
        if model_cls is None:
            raise SynthicError("__model__ not defined")

        table = model_cls.__table__
        generated = set(self._get_fields_meta())
        columns = tuple(
            col.name
            for col in table.columns
            if col.name in generated or not col.primary_key
        )  # fmt: skip
        return WriteTarget(table=table, columns=columns)


def bind_run_session(
    generator: Generator, session: Session | AsyncSession
) -> None:
    """Point this run at the session passed to save(), including Ref cursors."""

    generator._session = session
    context = generator._context
    if context is not None:
        context.session = session
        context.refrigerator_cache.clear()


def prepare_save(generator: Generator, *, dry_run: bool) -> None:
    """Apply the dry-run flag without callers touching generator internals."""

    generator._dry_run = dry_run or generator._dry_run


def write_target(generator: Generator) -> WriteTarget:
    """Table and column list for the active writer."""
    return generator._write_target()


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
