"""Synthic - Synthetic Data Generator for PostgreSQL."""

from .generator import Generator
from .refrigerator import Refrigerator
from .fields import field, self_reference, FieldMeta
from .markers import NULL, FieldMode
from .exceptions import SynticError, SynticExhaustedError, SynticDependencyError

__version__ = "0.1.0"
__all__ = [
    "Generator",
    "Refrigerator",
    "field",
    "self_reference",
    "NULL",
    "FieldMode",
    "FieldMeta",
    "SynticError",
    "SynticExhaustedError",
    "SynticDependencyError",
]
