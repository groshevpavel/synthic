"""Fallback for bare Python types. Checked last."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Column

from ..context import GenerationContext
from ..fields import FieldMeta
from ..markers import NULL


def _column_python_type(column: Column[Any] | None) -> Any:
    if column is None:
        return None
    return getattr(column.type, "python_type", None)


class BasicTypeStrategy:
    def supports(self, meta: FieldMeta, column: Column[Any] | None) -> bool:
        del meta, column
        return True

    def generate(self, meta: FieldMeta, column: Column[Any] | None, context: GenerationContext) -> Any:
        python_type = meta.python_type
        column_type = _column_python_type(column)
        if python_type is str or column_type is str:
            return context.faker.pystr(min_chars=5, max_chars=20)
        if python_type is int or column_type is int:
            return context.random.randint(1, 1000000)
        if python_type is float or column_type is float:
            return context.random.random() * 1000
        if python_type is bool or column_type is bool:
            return context.random.random() > 0.5
        return NULL
