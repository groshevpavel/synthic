"""Public value-generation strategy."""

from __future__ import annotations

from typing import Any, Protocol

from sqlalchemy import Column

from ..context import GenerationContext
from ..fields import FieldMeta


class ValueStrategy(Protocol):
    """Strategy selected for one field."""

    def supports(self, meta: FieldMeta, column: Column[Any] | None) -> bool:
        """Return whether this strategy handles the field."""

    def generate(
        self,
        meta: FieldMeta,
        column: Column[Any] | None,
        context: GenerationContext,
    ) -> Any:
        """Return one value."""
