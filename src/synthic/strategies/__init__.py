"""Generation strategies."""

from .base import ValueStrategy
from .basic import BasicTypeStrategy
from .callable import CallableStrategy
from .enum import EnumStrategy
from .faker import FakerStrategy
from .null import NullStrategy
from .reference import RefrigeratorStrategy
from .registry import StrategyRegistry, register_strategy
from .selfref import SelfReferenceStrategy
from .static import StaticStrategy

__all__ = [
    "BasicTypeStrategy",
    "CallableStrategy",
    "EnumStrategy",
    "FakerStrategy",
    "NullStrategy",
    "RefrigeratorStrategy",
    "SelfReferenceStrategy",
    "StaticStrategy",
    "StrategyRegistry",
    "ValueStrategy",
    "register_strategy",
]
