"""Point and polygon WKT. Imports shapely only when a value is generated."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Column

from ...context import GenerationContext
from ...fields import FieldMeta
from ...markers import FieldMode


class GeoStrategy:
    def supports(self, meta: FieldMeta, column: Column[Any] | None) -> bool:
        del column
        return meta.mode == FieldMode.GEO and meta.geo_type is not None

    def generate(
        self,
        meta: FieldMeta,
        column: Column[Any] | None,
        context: GenerationContext,
    ) -> Any:
        del column
        # shapely has no py.typed; types-shapely is not a project dependency.
        from shapely.geometry import (  # type: ignore[import-untyped]
            Point,
            Polygon,
        )

        rng = context.random
        if meta.geo_type == "polygon":
            x = rng.random() * 10
            y = rng.random() * 10
            return Polygon(
                [(x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1), (x, y)]
            ).wkt

        x = rng.random() * 360 - 180
        y = rng.random() * 180 - 90
        return Point(x, y).wkt
