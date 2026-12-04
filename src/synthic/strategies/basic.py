"""Fallback for bare Python types. Checked last."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import Column

from ..context import GenerationContext
from ..fields import FieldMeta
from ..markers import NULL

_BARE_PROVIDERS = {
    int: "pyint",
    float: "pyfloat",
    bool: "pybool",
    str: "word",
    date: "date",
    datetime: "date_time_this_year",
    uuid.UUID: "uuid4",
}


def _column_python_type(column: Column[Any] | None) -> Any:
    if column is None:
        return None
    return getattr(column.type, "python_type", None)


def _provider_for(python_type: Any) -> str | None:
    return _BARE_PROVIDERS.get(python_type)


class BasicTypeStrategy:
    def supports(self, meta: FieldMeta, column: Column[Any] | None) -> bool:
        del meta, column
        return True

    def generate(
        self,
        meta: FieldMeta,
        column: Column[Any] | None,
        context: GenerationContext,
    ) -> Any:
        provider = _provider_for(meta.python_type)
        if provider is None:
            provider = _provider_for(_column_python_type(column))
        if provider is None:
            return NULL

        value = getattr(context.faker, provider)()
        if provider == "date" and isinstance(value, str):
            return date.fromisoformat(value[:10])
        return value
