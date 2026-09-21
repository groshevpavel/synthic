"""Main generator class with topological sorting."""

from __future__ import annotations

import logging
from collections.abc import Generator as TypingGenerator
from graphlib import TopologicalSorter
from typing import (
    Any,
    get_type_hints,
)

from sqlalchemy import Column
from sqlalchemy.orm import Session

from .context import GenerationContext
from .exceptions import SynthicDependencyError, SynthicError, SynthicExhaustedError
from .fields import FieldMeta
from .markers import NULL, FieldMode
from .random import RandomSource
from .refrigerator import Refrigerator
from .strategies import StrategyRegistry

logger = logging.getLogger(__name__)


class Generator:
    """Synthetic data generator with dependency resolution."""

    __model__: type[Any] | None = None

    def __init__(
        self,
        how_many: int = 10,
        session: Any | None = None,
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
    ) -> None:
        """Save generated data."""
        self._dry_run = dry_run or self._dry_run

        if self._dry_run:
            for _ in self.yield_models(count):
                pass
            return

        if strategy == "orm":
            self._save_orm(session, count)
        elif strategy == "bulk":
            self._save_bulk(session, count, batch_size)
        elif strategy == "copy":
            self._save_copy(session, count, batch_size)
        else:
            raise SynthicError(f"Unknown strategy: {strategy}")

    def _save_orm(self, session: Session, count: int | None) -> None:
        """Standard ORM insert."""
        for model in self.yield_models(count):
            session.add(model)
        session.commit()

    def _save_bulk(self, session: Session, count: int | None, batch_size: int) -> None:
        """Bulk insert using SQLAlchemy Core."""
        from sqlalchemy import insert

        count = count or self._how_many
        model_cls = self.__model__
        if model_cls is None:
            raise SynthicError("__model__ not defined")
        table = model_cls.__table__
        batch: list[dict[str, Any]] = []

        for i, model in enumerate(self.yield_models(count), 1):
            row = {
                col.name: value
                for col in table.columns
                if hasattr(model, col.name)
                for value in (getattr(model, col.name),)
                if not (value is None and bool(getattr(col, "primary_key", False)))
            }
            batch.append(row)

            if len(batch) >= batch_size:
                session.execute(insert(table), batch)
                session.commit()
                logger.info(f"Bulk inserted {i}/{count}")
                batch = []

        if batch:
            session.execute(insert(table), batch)
            session.commit()

    def _save_copy(self, session: Session, count: int | None, batch_size: int) -> None:
        """PostgreSQL COPY protocol."""
        import io

        count = count or self._how_many
        model_cls = self.__model__
        if model_cls is None:
            raise SynthicError("__model__ not defined")
        table = model_cls.__table__
        generated = set(self._get_fields_meta())
        columns = [col.name for col in table.columns if col.name in generated or not col.primary_key]

        conn = session.connection()
        raw_conn = conn.engine.raw_connection()
        cursor = raw_conn.cursor()

        try:
            buffer = io.StringIO()

            for i, model in enumerate(self.yield_models(count), 1):
                row = []
                for col in columns:
                    val = getattr(model, col, None)
                    if val is None or val is NULL:
                        row.append("\\N")
                    elif isinstance(val, (dict, list)):
                        import json

                        row.append(json.dumps(val))
                    else:
                        row.append(str(val))

                buffer.write("\t".join(row) + "\n")

                if i % batch_size == 0:
                    buffer.seek(0)
                    cursor.copy_from(buffer, table.name, columns=columns, null="\\N")
                    raw_conn.commit()
                    logger.info(f"COPY {i}/{count}")
                    buffer = io.StringIO()

            if buffer.tell() > 0:
                buffer.seek(0)
                cursor.copy_from(buffer, table.name, columns=columns, null="\\N")
                raw_conn.commit()
        finally:
            cursor.close()
            raw_conn.close()
