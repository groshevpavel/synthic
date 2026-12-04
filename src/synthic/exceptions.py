"""Exception hierarchy: canonical Synthic* names plus deprecated Syntic* aliases."""

from __future__ import annotations

import warnings
from typing import Any

_ALIAS_TO_CANONICAL = {
    "SynticError": "SynthicError",
    "SynticExhaustedError": "SynthicExhaustedError",
    "SynticDependencyError": "SynthicDependencyError",
    "SynticTypeError": "SynthicTypeError",
    "SynticRuntimeError": "SynthicRuntimeError",
}


class SynthicError(Exception):
    """Base exception for all synthic errors."""


class SynthicRuntimeError(SynthicError, RuntimeError):
    """Runtime error during generation."""


class SynthicExhaustedError(SynthicRuntimeError):
    """Raised when unique values are exhausted."""


class SynthicDependencyError(SynthicError):
    """Circular dependency or missing dependency."""


class SynthicTypeError(SynthicError):
    """Type mismatch error."""


class SynthicConfigError(SynthicError):
    """Invalid generator schema or field configuration."""


def __getattr__(name: str) -> Any:
    canonical = _ALIAS_TO_CANONICAL.get(name)
    if canonical is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

    warnings.warn(
        f"{name} is deprecated; use {canonical}",
        DeprecationWarning,
        stacklevel=2,
    )
    return globals()[canonical]
