"""Faker provider strategy."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Column

from ..context import GenerationContext
from ..exceptions import SynthicError, SynthicExhaustedError
from ..fields import FieldMeta
from ..markers import FieldMode


class FakerStrategy:
    def supports(self, meta: FieldMeta, column: Column[Any] | None) -> bool:
        del column
        return meta.mode == FieldMode.FAKER and meta.provider is not None

    def generate(self, meta: FieldMeta, column: Column[Any] | None, context: GenerationContext) -> Any:
        del column
        from faker.exceptions import UniquenessException

        provider = meta.provider
        if provider is None:
            raise SynthicError(f"Faker provider missing for field {meta.name}")

        faker = context.faker_for(meta.locale)
        provider_fn = getattr(faker, provider)
        if meta.unique:
            try:
                unique_fn = getattr(faker.unique, provider)
                return unique_fn()
            except UniquenessException as exc:
                raise SynthicExhaustedError(f"Unique values exhausted for field {meta.name}") from exc
        return provider_fn()
