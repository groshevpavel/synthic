"""Generation strategies to reduce cognitive complexity."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any

from sqlalchemy import Column
from sqlalchemy.types import Enum as SQLEnum

from .exceptions import SynticError
from .fields import FieldMeta
from .markers import NULL, FieldMode

if TYPE_CHECKING:
    from .types import GenerationContext


class ValueStrategy(ABC):
    """Abstract strategy for generating field values."""

    @abstractmethod
    def supports(self, meta: FieldMeta, column: Column[Any] | None) -> bool:
        """Check if this strategy supports the given field."""
        pass

    @abstractmethod
    def generate(self, meta: FieldMeta, column: Column[Any] | None, context: GenerationContext) -> Any:
        """Generate a value."""
        pass


class NullStrategy(ValueStrategy):
    """Handles NULL values."""

    def supports(self, meta: FieldMeta, column: Column[Any] | None) -> bool:
        return meta.mode == FieldMode.NULL

    def generate(self, meta: FieldMeta, column: Column[Any] | None, context: GenerationContext) -> None:
        return None


class StaticStrategy(ValueStrategy):
    """Handles static values."""

    def supports(self, meta: FieldMeta, column: Column[Any] | None) -> bool:
        return meta.static_value is not NULL

    def generate(self, meta: FieldMeta, column: Column[Any] | None, context: GenerationContext) -> Any:
        return meta.static_value


class FakerStrategy(ValueStrategy):
    """Handles Faker provider generation."""

    def supports(self, meta: FieldMeta, column: Column[Any] | None) -> bool:
        return meta.mode == FieldMode.FAKER and meta.provider is not None

    def generate(self, meta: FieldMeta, column: Column[Any] | None, context: GenerationContext) -> Any:
        from faker.exceptions import UniquenessException

        provider = meta.provider
        if provider is None:
            raise SynticError(f"Faker provider missing for field {meta.name}")

        faker = context.faker
        if meta.locale:
            from faker import Faker

            faker = Faker(meta.locale)

        provider_fn = getattr(faker, provider)

        if meta.unique:
            try:
                unique_fn = getattr(faker.unique, provider)
                return unique_fn()
            except UniquenessException:
                base = provider_fn()
                return f"{base}_{faker.random_int()}"

        return provider_fn()


class RefrigeratorStrategy(ValueStrategy):
    """Handles foreign key references."""

    def supports(self, meta: FieldMeta, column: Column[Any] | None) -> bool:
        return meta.mode == FieldMode.REFRIGERATOR and meta.source is not None

    def generate(self, meta: FieldMeta, column: Column[Any] | None, context: GenerationContext) -> Any:

        source = meta.source
        if source is None:
            raise SynticError(f"Refrigerator source missing for field {meta.name}")

        if source not in context.refrigerator_cache:
            ref = source(
                how_many=100,
                session=context.session,
            )
            if context.session:
                ref.load()
            context.refrigerator_cache[source] = ref

        ref = context.refrigerator_cache[source]
        return ref.get_value(meta.name)


class SelfReferenceStrategy(ValueStrategy):
    """Handles self-referencing fields."""

    def supports(self, meta: FieldMeta, column: Column[Any] | None) -> bool:
        return meta.mode == FieldMode.SELF_REF

    def generate(self, meta: FieldMeta, column: Column[Any] | None, context: GenerationContext) -> Any:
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

    def supports(self, meta: FieldMeta, column: Column[Any] | None) -> bool:
        return meta.mode == FieldMode.CALLABLE and meta.callable_fn is not None

    def generate(self, meta: FieldMeta, column: Column[Any] | None, context: GenerationContext) -> Any:
        import functools

        fn = meta.callable_fn
        if fn is None:
            raise SynticError(f"Callable missing for field {meta.name}")
        bound = functools.partial(fn, context)
        return bound()


class EnumStrategy(ValueStrategy):
    """Handles SQLAlchemy Enum types."""

    def supports(self, meta: FieldMeta, column: Column[Any] | None) -> bool:
        if column is None:
            return False
        return isinstance(column.type, SQLEnum)

    def generate(self, meta: FieldMeta, column: Column[Any] | None, context: GenerationContext) -> Any:
        if column is None or not isinstance(column.type, SQLEnum):
            return None
        return context.random_state.choice(column.type.enums)


class BasicTypeStrategy(ValueStrategy):
    """Fallback for basic Python types."""

    def supports(self, meta: FieldMeta, column: Column[Any] | None) -> bool:
        return True  # Fallback

    def generate(self, meta: FieldMeta, column: Column[Any] | None, context: GenerationContext) -> Any:
        python_type = meta.python_type

        if python_type is str or (column and getattr(column.type, "python_type", None) is str):
            return context.faker.pystr(min_chars=5, max_chars=20)
        elif python_type is int or (column and getattr(column.type, "python_type", None) is int):
            return context.random_state.randint(1, 1000000)
        elif python_type is float or (column and getattr(column.type, "python_type", None) is float):
            return context.random_state.random() * 1000
        elif python_type is bool or (column and getattr(column.type, "python_type", None) is bool):
            return context.random_state.random() > 0.5

        return NULL


class StrategyRegistry:
    """Registry of generation strategies."""

    def __init__(self) -> None:
        self._strategies: list[ValueStrategy] = [
            NullStrategy(),
            StaticStrategy(),
            FakerStrategy(),
            RefrigeratorStrategy(),
            SelfReferenceStrategy(),
            CallableStrategy(),
            EnumStrategy(),
            BasicTypeStrategy(),  # Must be last
        ]

    def get_strategy(self, meta: FieldMeta, column: Column[Any] | None) -> ValueStrategy:
        """Get appropriate strategy for field."""
        for strategy in self._strategies:
            if strategy.supports(meta, column):
                return strategy
        raise SynticError(f"No strategy found for field {meta.name}")
