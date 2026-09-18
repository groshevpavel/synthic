"""Synthic - Synthetic Data Generator for PostgreSQL."""

from .exceptions import SynticDependencyError, SynticError, SynticExhaustedError
from .fields import FieldMeta, field, self_reference
from .generator import Generator
from .markers import NULL, FieldMode
from .refrigerator import Refrigerator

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
