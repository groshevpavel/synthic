"""Static value strategy."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Column

from ..context import GenerationContext
from ..fields import FieldMeta
from ..markers import NULL


class StaticStrategy:
    def supports(self, meta: FieldMeta, column: Column[Any] | None) -> bool:
        del column
        return meta.static_value is not NULL

    def generate(
        self,
        meta: FieldMeta,
        column: Column[Any] | None,
        context: GenerationContext,
    ) -> Any:
        del column, context
        return meta.static_value
