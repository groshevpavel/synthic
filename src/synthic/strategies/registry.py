"""Ordered strategy registry. Fallback stays last."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Column

from ..exceptions import SynthicError
from ..fields import FieldMeta
from .base import ValueStrategy
from .basic import BasicTypeStrategy
from .callable import CallableStrategy
from .contrib.array import ArrayStrategy
from .contrib.geo import GeoStrategy
from .contrib.jsonb import JsonStrategy
from .enum import EnumStrategy
from .faker import FakerStrategy
from .null import NullStrategy
from .reference import RefrigeratorStrategy
from .selfref import SelfReferenceStrategy
from .static import StaticStrategy

_user_strategies: list[ValueStrategy] = []


def register_strategy(strategy: ValueStrategy) -> None:
    """Register a user strategy. It is checked after built-ins and before the fallback."""
    _user_strategies.append(strategy)


class StrategyRegistry:
    def __init__(self) -> None:
        self._strategies: list[ValueStrategy] = [
            NullStrategy(),
            StaticStrategy(),
            FakerStrategy(),
            RefrigeratorStrategy(),
            SelfReferenceStrategy(),
            CallableStrategy(),
            EnumStrategy(),
            GeoStrategy(),
            JsonStrategy(),
            ArrayStrategy(),
            *_user_strategies,
            BasicTypeStrategy(),
        ]

    def get_strategy(
        self, meta: FieldMeta, column: Column[Any] | None
    ) -> ValueStrategy:
        for strategy in self._strategies:
            if strategy.supports(meta, column):
                return strategy

        raise SynthicError(f"No strategy found for field {meta.name}")
