"""Core types and protocols."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Union

if TYPE_CHECKING:
    from .refrigerator import Refrigerator

SessionType = Union[Any, Any]


class GenerationContext:
    """Context passed during field generation."""

    def __init__(
        self,
        session: SessionType | None = None,
        faker: Any = None,
        random_state: Any = None,
        generated_values: dict[str, Any] | None = None,
    ) -> None:
        self.session = session
        self.faker = faker
        self.random_state = random_state
        self.generated_values = generated_values or {}
        self.refrigerator_cache: dict[type[Any], Refrigerator] = {}
