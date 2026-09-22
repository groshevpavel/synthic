"""Inline Ref(...) cursor. Named Ref objects share one Refrigerator."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Column
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from ..context import GenerationContext
from ..exceptions import SynthicError
from ..fields import FieldMeta, Ref
from ..markers import FieldMode
from ..refrigerator import Refrigerator


def _source_class(ref: Ref) -> type[Refrigerator]:
    cached = getattr(ref, "_source_cls", None)
    if isinstance(cached, type):
        return cached
    column = ref.column
    key = getattr(column, "key", None) or getattr(column, "name", "id")
    namespace: dict[str, Any] = {"__annotations__": {key: column}, "__module__": __name__}
    if ref.query is not None:
        query_fn = ref.query

        def __query__(self: Refrigerator, query: Any) -> Any:
            del self
            return query_fn(query)

        namespace["__query__"] = __query__
    cls = type("InlineRef", (Refrigerator,), namespace)
    object.__setattr__(ref, "_source_cls", cls)
    return cls


def _sync_session(context: GenerationContext) -> Session | None:
    session = context.session
    if session is None or isinstance(session, AsyncSession):
        return None
    return session


def _new_cursor(ref: Ref, context: GenerationContext) -> Refrigerator:
    cls = _source_class(ref)
    session = _sync_session(context)
    cursor = cls(
        how_many=ref.how_many,
        session=session,
        mode=ref.mode,
        batch_size=ref.batch_size,
    )
    if ref.unique:
        cursor.unique_only()
    if session is not None:
        cursor.load()
    return cursor


class RefrigeratorStrategy:
    def supports(self, meta: FieldMeta, column: Column[Any] | None) -> bool:
        del column
        return meta.mode == FieldMode.REFRIGERATOR and (meta.ref_spec is not None or meta.source is not None)

    def generate(self, meta: FieldMeta, column: Column[Any] | None, context: GenerationContext) -> Any:
        del column
        ref = meta.ref_spec
        if isinstance(ref, Ref):
            return _value_from_ref(meta, ref, context)
        source = meta.source
        if source is None:
            raise SynthicError(f"Refrigerator source missing for field {meta.name}")
        if source not in context.refrigerator_cache:
            session = _sync_session(context)
            inst = source(how_many=100, session=session)
            if session is not None:
                inst.load()
            context.refrigerator_cache[source] = inst
        return context.refrigerator_cache[source].get_value(meta.name)


def _cursor_key(meta: FieldMeta, ref: Ref, context: GenerationContext) -> Any:
    if ref.name:
        return id(ref)
    owner = getattr(context, "owner", None)
    return (type(owner), meta.name)


def _value_from_ref(meta: FieldMeta, ref: Ref, context: GenerationContext) -> Any:
    column_key = getattr(ref.column, "key", None) or meta.name
    key = _cursor_key(meta, ref, context)
    cursor = context.refrigerator_cache.get(key)
    if not isinstance(cursor, Refrigerator):
        cursor = _new_cursor(ref, context)
        context.refrigerator_cache[key] = cursor
    return cursor.get_value(column_key)
