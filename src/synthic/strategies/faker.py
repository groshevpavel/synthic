"""Faker provider strategy."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import Column, Date, DateTime

from ..context import GenerationContext
from ..exceptions import SynthicError, SynthicExhaustedError
from ..fields import FieldMeta
from ..markers import FieldMode


class FakerStrategy:
    def supports(self, meta: FieldMeta, column: Column[Any] | None) -> bool:
        del column
        return meta.mode == FieldMode.FAKER and meta.provider is not None

    def generate(
        self,
        meta: FieldMeta,
        column: Column[Any] | None,
        context: GenerationContext,
    ) -> Any:
        from faker.exceptions import UniquenessException

        provider = meta.provider
        if provider is None:
            raise SynthicError(f"Faker provider missing for field {meta.name}")

        faker = context.faker_for(meta.locale)
        provider_fn = getattr(faker, provider)
        if meta.unique:
            try:
                unique_fn = getattr(faker.unique, provider)
                return _coerce_temporal(unique_fn(), column)
            except UniquenessException as exc:
                raise SynthicExhaustedError(
                    f"Unique values exhausted for field {meta.name}"
                ) from exc

        return _coerce_temporal(provider_fn(), column)


def _coerce_temporal(value: Any, column: Column[Any] | None) -> Any:
    if column is None or not isinstance(value, str):
        return value

    column_type = column.type
    if isinstance(column_type, DateTime):
        text = value.replace(" ", "T")
        if len(text) == 10:
            return datetime.combine(
                date.fromisoformat(text), datetime.min.time()
            )
        return datetime.fromisoformat(text)
    if isinstance(column_type, Date):
        return date.fromisoformat(value[:10])

    return value
