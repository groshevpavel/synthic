"""Build a dict from faker provider names."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Column

from ...context import GenerationContext
from ...fields import FieldMeta
from ...markers import FieldMode


def _build(spec: dict[str, Any], faker: Any) -> dict[str, Any]:
    built: dict[str, Any] = {}
    for key, provider in spec.items():
        if isinstance(provider, dict):
            built[key] = _build(provider, faker)
        else:
            built[key] = getattr(faker, str(provider))()

    return built


class JsonStrategy:
    def supports(self, meta: FieldMeta, column: Column[Any] | None) -> bool:
        del column
        return (
            meta.mode == FieldMode.JSON_BUILDER and meta.json_schema is not None
        )

    def generate(
        self,
        meta: FieldMeta,
        column: Column[Any] | None,
        context: GenerationContext,
    ) -> Any:
        del column
        schema = meta.json_schema or {}
        return _build(schema, context.faker_for(meta.locale))
