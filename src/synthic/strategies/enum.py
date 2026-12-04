"""SQLAlchemy Enum columns."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Column
from sqlalchemy.types import Enum as SQLEnum

from ..context import GenerationContext
from ..fields import FieldMeta


class EnumStrategy:
    def supports(self, meta: FieldMeta, column: Column[Any] | None) -> bool:
        del meta
        if column is None:
            return False
        return isinstance(column.type, SQLEnum)

    def generate(
        self,
        meta: FieldMeta,
        column: Column[Any] | None,
        context: GenerationContext,
    ) -> Any:
        del meta
        if column is None or not isinstance(column.type, SQLEnum):
            return None

        return context.random.choice(list(column.type.enums))
