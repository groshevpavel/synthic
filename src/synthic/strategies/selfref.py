"""Self-reference reads previously generated primary keys."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Column

from ..context import GenerationContext
from ..fields import FieldMeta
from ..markers import NULL, FieldMode


class SelfReferenceStrategy:
    def supports(self, meta: FieldMeta, column: Column[Any] | None) -> bool:
        del column
        return meta.mode == FieldMode.SELF_REF

    def generate(
        self,
        meta: FieldMeta,
        column: Column[Any] | None,
        context: GenerationContext,
    ) -> Any:
        del column
        if context.random.random() < meta.null_probability:
            return NULL

        pk_name = getattr(context, "pk_name", None)
        key = pk_name if isinstance(pk_name, str) else meta.name
        previous = context.generated_values.get(key, [])
        if isinstance(previous, list) and previous:
            return context.random.choice(previous)
        return NULL
