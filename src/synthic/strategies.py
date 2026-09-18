"""Generation strategies to reduce cognitive complexity."""
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, TYPE_CHECKING

from sqlalchemy import Column, Integer, String, Float, Boolean, JSON, ARRAY
from sqlalchemy.types import Enum as SQLEnum

from .fields import FieldMeta
from .markers import FieldMode, NULL
from .exceptions import SynticError

if TYPE_CHECKING:
    from .types import GenerationContext


class ValueStrategy(ABC):
    """Abstract strategy for generating field values."""

    @abstractmethod
    def supports(self, meta: FieldMeta, column: Optional[Column[Any]]) -> bool:
        """Check if this strategy supports the given field."""
        pass

    @abstractmethod
    def generate(self, meta: FieldMeta, column: Optional[Column[Any]], context: GenerationContext) -> Any:
        """Generate a value."""
        pass


class NullStrategy(ValueStrategy):
    """Handles NULL values."""

    def supports(self, meta: FieldMeta, column: Optional[Column[Any]]) -> bool:
        return meta.mode == FieldMode.NULL or meta.static_value is NULL

    def generate(self, meta: FieldMeta, column: Optional[Column[Any]], context: GenerationContext) -> None:
        return None


class StaticStrategy(ValueStrategy):
    """Handles static values."""

    def supports(self, meta: FieldMeta, column: Optional[Column[Any]]) -> bool:
        return meta.static_value is not NULL

    def generate(self, meta: FieldMeta, column: Optional[Column[Any]], context: GenerationContext) -> Any:
        return meta.static_value


class FakerStrategy(ValueStrategy):
    """Handles Faker provider generation."""

    def supports(self, meta: FieldMeta, column: Optional[Column[Any]]) -> bool:
        return meta.mode == FieldMode.FAKER and meta.provider is not None

    def generate(self, meta: FieldMeta, column: Optional[Column[Any]], context: GenerationContext) -> Any:
        from faker.exceptions import UniquenessException

        faker = context.faker
        if meta.locale:
            from faker import Faker
            faker = Faker(meta.locale)

        provider_fn = getattr(faker, meta.provider)

        if meta.unique:
            try:
                unique_fn = getattr(faker.unique, meta.provider)
                return unique_fn()
            except UniquenessException:
                base = provider_fn()
                return f"{base}_{faker.random_int()}"

        return provider_fn()


class RefrigeratorStrategy(ValueStrategy):
    """Handles foreign key references."""

    def supports(self, meta: FieldMeta, column: Optional[Column[Any]]) -> bool:
        return meta.mode == FieldMode.REFRIGERATOR and meta.source is not None

    def generate(self, meta: FieldMeta, column: Optional[Column[Any]], context: GenerationContext) -> Any:
        from .refrigerator import Refrigerator

        if meta.source not in context.refrigerator_cache:
            ref = meta.source(
                how_many=100,
                session=context.session,
            )
            if context.session:
                ref.load()
            context.refrigerator_cache[meta.source] = ref

        ref = context.refrigerator_cache[meta.source]
        return ref.get_value(meta.name)


class SelfReferenceStrategy(ValueStrategy):
    """Handles self-referencing fields."""

    def supports(self, meta: FieldMeta, column: Optional[Column[Any]]) -> bool:
        return meta.mode == FieldMode.SELF_REF

    def generate(self, meta: FieldMeta, column: Optional[Column[Any]], context: GenerationContext) -> Any:
        import random
        if random.random() < meta.null_probability:
            return NULL

        key = meta.name
        if key in context.generated_values:
            previous = context.generated_values[key]
            if isinstance(previous, list) and previous:
                return random.choice(previous)
        return NULL


class CallableStrategy(ValueStrategy):
    """Handles callable field generation."""

    def supports(self, meta: FieldMeta, column: Optional[Column[Any]]) -> bool:
        return meta.mode == FieldMode.CALLABLE and meta.callable_fn is not None

    def generate(self, meta: FieldMeta, column: Optional[Column[Any]], context: GenerationContext) -> Any:
        import functools
        bound = functools.partial(meta.callable_fn, context)
        return bound()


class EnumStrategy(ValueStrategy):
    """Handles SQLAlchemy Enum types."""

    def supports(self, meta: FieldMeta, column: Optional[Column[Any]]) -> bool:
        if column is None:
            return False
        return isinstance(column.type, SQLEnum)

    def generate(self, meta: FieldMeta, column: Optional[Column[Any]], context: GenerationContext) -> Any:
        if column is None:
            return None
        return context.random_state.choice(column.type.enums)


class BasicTypeStrategy(ValueStrategy):
    """Fallback for basic Python types."""

    def supports(self, meta: FieldMeta, column: Optional[Column[Any]]) -> bool:
        return True  # Fallback

    def generate(self, meta: FieldMeta, column: Optional[Column[Any]], context: GenerationContext) -> Any:
        python_type = meta.python_type

        if python_type == str or (column and getattr(column.type, "python_type", None) == str):
            return context.faker.pystr(min_chars=5, max_chars=20)
        elif python_type == int or (column and getattr(column.type, "python_type", None) == int):
            return context.random_state.randint(1, 1000000)
        elif python_type == float or (column and getattr(column.type, "python_type", None) == float):
            return context.random_state.random() * 1000
        elif python_type == bool or (column and getattr(column.type, "python_type", None) == bool):
            return context.random_state.random() > 0.5

        return NULL


class StrategyRegistry:
    """Registry of generation strategies."""

    def __init__(self) -> None:
        self._strategies: List[ValueStrategy] = [
            NullStrategy(),
            StaticStrategy(),
            FakerStrategy(),
            RefrigeratorStrategy(),
            SelfReferenceStrategy(),
            CallableStrategy(),
            EnumStrategy(),
            BasicTypeStrategy(),  # Must be last
        ]

    def get_strategy(self, meta: FieldMeta, column: Optional[Column[Any]]) -> ValueStrategy:
        """Get appropriate strategy for field."""
        for strategy in self._strategies:
            if strategy.supports(meta, column):
                return strategy
        raise SynticError(f"No strategy found for field {meta.name}")
