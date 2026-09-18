"""Core types and protocols."""
from __future__ import annotations

from typing import Any, Dict, Optional, Union, TYPE_CHECKING

if TYPE_CHECKING:
    from .refrigerator import Refrigerator

SessionType = Union[Any, Any]


class GenerationContext:
    """Context passed during field generation."""

    def __init__(
        self,
        session: Optional[SessionType] = None,
        faker: Optional[Any] = None,
        random_state: Optional[Any] = None,
        generated_values: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.session = session
        self.faker = faker
        self.random_state = random_state
        self.generated_values = generated_values or {}
        self.refrigerator_cache: Dict[type, Refrigerator] = {}
