"""@derived methods."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Column

from ..context import GenerationContext
from ..exceptions import SynthicError
from ..fields import FieldMeta, RowView
from ..markers import FieldMode


class CallableStrategy:
    def supports(self, meta: FieldMeta, column: Column[Any] | None) -> bool:
        del column
        return meta.mode == FieldMode.CALLABLE and meta.callable_fn is not None

    def generate(
        self,
        meta: FieldMeta,
        column: Column[Any] | None,
        context: GenerationContext,
    ) -> Any:
        del column
        fn = meta.callable_fn
        if fn is None:
            raise SynthicError(f"Callable missing for field {meta.name}")

        row = getattr(context, "row", {})
        if not isinstance(row, dict):
            row = {}

        return fn(context.owner, RowView(row))
