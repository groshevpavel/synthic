"""PostgreSQL ARRAY values."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Column

from ...context import GenerationContext
from ...fields import FieldMeta
from ...markers import FieldMode


def _item_type(column: Column[Any] | None, meta: FieldMeta) -> Any:
    if column is not None:
        item = getattr(column.type, "item_type", None)
        if item is not None:
            return getattr(item, "python_type", str)

    return (
        meta.python_type if meta.python_type in {str, int, float, bool} else str
    )


class ArrayStrategy:
    def supports(self, meta: FieldMeta, column: Column[Any] | None) -> bool:
        del column
        return meta.mode == FieldMode.ARRAY

    def generate(
        self,
        meta: FieldMeta,
        column: Column[Any] | None,
        context: GenerationContext,
    ) -> Any:
        length = meta.array_length if meta.array_length is not None else 1
        item = _item_type(column, meta)
        values: list[Any] = []
        for _ in range(length):
            if item is int:
                values.append(context.random.randint(1, 1000))
            elif item is float:
                values.append(context.random.random())
            elif item is bool:
                values.append(context.random.random() > 0.5)
            else:
                values.append(context.faker.pystr(min_chars=3, max_chars=8))

        return values
