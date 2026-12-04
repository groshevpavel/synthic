"""Inline Ref(...) cursor. Named Ref objects share one cursor per run."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Column
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from ..context import GenerationContext
from ..exceptions import SynthicError
from ..fields import FieldMeta, Ref
from ..markers import FieldMode
from ..sources.base import RowCursor


def _sync_session(context: GenerationContext) -> Session | None:
    session = context.session
    if session is None or isinstance(session, AsyncSession):
        return None

    return session


def _cursor_seed(context: GenerationContext, field_name: str) -> int | None:
    """Offset the run seed by the field's stable schema index.

    ``hash()`` is not used: it changes between processes. Named refs share one
    cursor, so they stay correlated. Two unnamed refs must not.
    """

    seed = context._seed
    if seed is None:
        return None

    owner = context.owner
    schema = (
        getattr(type(owner), "__synthic_schema__", None)
        if owner is not None
        else None
    )
    order = schema.order if schema is not None else ()
    try:
        index = order.index(field_name)
    except ValueError:
        index = 0

    return seed + index


def _new_cursor(
    ref: Ref, meta: FieldMeta, context: GenerationContext, *, load_sync: bool
) -> RowCursor:
    session = _sync_session(context) if load_sync else None
    cursor = RowCursor(
        columns=[ref.column],
        how_many=ref.how_many,
        session=session,
        mode=ref.mode,
        batch_size=ref.batch_size,
        seed=_cursor_seed(context, meta.name),
        query=ref.query,
        unique=ref.unique,
    )
    if session is not None:
        cursor.load()

    return cursor


def _cursor_key(meta: FieldMeta, ref: Ref, context: GenerationContext) -> Any:
    if ref.name:
        return id(ref)

    owner = getattr(context, "owner", None)
    return (type(owner), meta.name)


class RefrigeratorStrategy:
    def supports(self, meta: FieldMeta, column: Column[Any] | None) -> bool:
        del column
        return meta.mode == FieldMode.REFRIGERATOR and isinstance(
            meta.ref_spec, Ref
        )

    def generate(
        self,
        meta: FieldMeta,
        column: Column[Any] | None,
        context: GenerationContext,
    ) -> Any:
        del column
        ref = meta.ref_spec
        if not isinstance(ref, Ref):
            raise SynthicError(
                f"Refrigerator source missing for field {meta.name}"
            )

        return _value_from_ref(meta, ref, context)


def _value_from_ref(
    meta: FieldMeta, ref: Ref, context: GenerationContext
) -> Any:
    column_key = getattr(ref.column, "key", None) or meta.name
    key = _cursor_key(meta, ref, context)
    cursor = context.refrigerator_cache.get(key)
    if not isinstance(cursor, RowCursor):
        cursor = _new_cursor(ref, meta, context, load_sync=True)
        context.refrigerator_cache[key] = cursor

    return cursor.get_value(column_key)


async def preload_refs(generator: Any, session: AsyncSession) -> None:
    """Open every Ref cursor on the async session before sync generation."""

    context = generator._ensure_context()
    schema = generator.__class__.__synthic_schema__
    for meta in schema.fields.values():
        ref = meta.ref_spec
        if not isinstance(ref, Ref):
            continue
        key = _cursor_key(meta, ref, context)
        if isinstance(context.refrigerator_cache.get(key), RowCursor):
            continue
        cursor = _new_cursor(ref, meta, context, load_sync=False)
        await cursor.aload(session)
        context.refrigerator_cache[key] = cursor
