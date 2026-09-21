"""Synthic - Synthetic Data Generator for PostgreSQL."""

from __future__ import annotations

from typing import Any

from .exceptions import (
    SynthicConfigError,
    SynthicDependencyError,
    SynthicError,
    SynthicExhaustedError,
    SynthicRuntimeError,
    SynthicTypeError,
)
from .fields import FieldMeta, field, self_reference
from .generator import AsyncGenerator, Generator
from .markers import NULL, FieldMode
from .refrigerator import Refrigerator
from .writers import GenerationResult

__version__ = "0.1.0"
__all__ = [
    "Generator",
    "AsyncGenerator",
    "GenerationResult",
    "Refrigerator",
    "field",
    "self_reference",
    "NULL",
    "FieldMode",
    "FieldMeta",
    "SynthicError",
    "SynthicConfigError",
    "SynthicExhaustedError",
    "SynthicDependencyError",
    "SynthicTypeError",
    "SynthicRuntimeError",
    "SynticError",
    "SynticExhaustedError",
    "SynticDependencyError",
    "SynticTypeError",
    "SynticRuntimeError",
]


def __getattr__(name: str) -> Any:
    from . import exceptions as exc_mod

    if name in exc_mod._ALIAS_TO_CANONICAL:
        return getattr(exc_mod, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
