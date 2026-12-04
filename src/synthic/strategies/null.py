"""NULL marker strategy."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Column

from ..context import GenerationContext
from ..fields import FieldMeta
from ..markers import FieldMode


class NullStrategy:
    def supports(self, meta: FieldMeta, column: Column[Any] | None) -> bool:
        del column
        return meta.mode == FieldMode.NULL

    def generate(
        self,
        meta: FieldMeta,
        column: Column[Any] | None,
        context: GenerationContext,
    ) -> None:
        del meta, column, context
        return None
