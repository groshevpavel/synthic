"""Tests for generation strategies."""

from datetime import date, datetime
from enum import Enum
from unittest.mock import Mock

import pytest
from faker import Faker
from faker.exceptions import UniquenessException
from sqlalchemy import Column, Date, DateTime
from sqlalchemy.types import Enum as SQLEnum

from synthic.context import GenerationContext
from synthic.exceptions import SynthicError, SynthicExhaustedError
from synthic.fields import FieldMeta
from synthic.markers import NULL, FieldMode
from synthic.random import RandomSource
from synthic.strategies import (
    BasicTypeStrategy,
    CallableStrategy,
    EnumStrategy,
    FakerStrategy,
    NullStrategy,
    RefrigeratorStrategy,
    SelfReferenceStrategy,
    StaticStrategy,
    StrategyRegistry,
)


class TestNullStrategy:
    def test_supports_null_mode(self):
        strategy = NullStrategy()
        meta = FieldMeta(name="test", mode=FieldMode.NULL)
        assert strategy.supports(meta, None) is True

    def test_supports_null_static(self):
        strategy = NullStrategy()
        meta = FieldMeta(name="test", mode=FieldMode.NULL, static_value=NULL)
        assert strategy.supports(meta, None) is True

    def test_generate_returns_none(self):
        strategy = NullStrategy()
        result = strategy.generate(FieldMeta(name="test"), None, Mock())
        assert result is None


class TestFakerStrategy:
    def test_supports_faker_mode(self):
        strategy = FakerStrategy()
        meta = FieldMeta(name="test", mode=FieldMode.FAKER, provider="name")
        assert strategy.supports(meta, None) is True

    def test_generate_basic(self):
        strategy = FakerStrategy()
        meta = FieldMeta(name="test", mode=FieldMode.FAKER, provider="name")
        context = Mock()
        faker = Mock()
        faker.name.return_value = "John Doe"
        context.faker_for.return_value = faker

        result = strategy.generate(meta, None, context)
        assert result == "John Doe"

    def test_generate_with_locale_builds_faker(self):
        strategy = FakerStrategy()
        meta = FieldMeta(
            name="test", mode=FieldMode.FAKER, provider="name", locale="en_US"
        )
        ctx = GenerationContext(
            random=RandomSource(seed=1), faker=Faker(), seed=1
        )
        value = strategy.generate(meta, None, ctx)
        assert isinstance(value, str)
        assert value
        again = GenerationContext(
            random=RandomSource(seed=1), faker=Faker(), seed=1
        )
        assert strategy.generate(meta, None, again) == value

    def test_date_provider_returns_a_date_for_a_date_column(self):
        strategy = FakerStrategy()
        meta = FieldMeta(name="born", mode=FieldMode.FAKER, provider="date")
        ctx = GenerationContext(
            random=RandomSource(seed=1), faker=Faker(), seed=1
        )
        value = strategy.generate(meta, Column("born", Date()), ctx)
        assert isinstance(value, date)

    def test_datetime_string_provider_returns_datetime(self):
        strategy = FakerStrategy()
        meta = FieldMeta(name="created", mode=FieldMode.FAKER, provider="date")
        ctx = GenerationContext(
            random=RandomSource(seed=1), faker=Faker(), seed=1
        )

        def as_text():
            return "2026-01-18 03:40:16"

        ctx.faker_for = lambda locale: type(
            "F", (), {"date": staticmethod(as_text)}
        )()
        value = strategy.generate(meta, Column("created", DateTime()), ctx)
        assert isinstance(value, datetime)
        assert value == datetime(2026, 1, 18, 3, 40, 16)

    def test_generate_requires_provider(self):
        strategy = FakerStrategy()
        meta = FieldMeta(name="test", mode=FieldMode.FAKER, provider=None)
        with pytest.raises(SynthicError):
            strategy.generate(meta, None, Mock())

    def test_generate_unique_fallback(self):
        strategy = FakerStrategy()
        meta = FieldMeta(
            name="test", mode=FieldMode.FAKER, provider="name", unique=True
        )
        context = Mock()
        faker = Mock()
        faker.name.return_value = "Jane"
        faker.unique.name.side_effect = UniquenessException()
        faker.random_int.return_value = 7
        context.faker_for.return_value = faker

        with pytest.raises(SynthicExhaustedError, match="exhausted"):
            strategy.generate(meta, None, context)


class TestStaticAndCallable:
    def test_static_generate(self):
        strategy = StaticStrategy()
        meta = FieldMeta(name="test", static_value="fixed")
        assert strategy.supports(meta, None) is True
        assert strategy.generate(meta, None, Mock()) == "fixed"

    def test_callable_generate(self):
        strategy = CallableStrategy()
        meta = FieldMeta(
            name="test",
            mode=FieldMode.CALLABLE,
            callable_fn=lambda owner, row: "from-fn",
        )
        context = Mock()
        context.owner = object()
        context.row = {}
        assert strategy.supports(meta, None) is True
        assert strategy.generate(meta, None, context) == "from-fn"

    def test_callable_requires_fn(self):
        strategy = CallableStrategy()
        meta = FieldMeta(name="test", mode=FieldMode.CALLABLE, callable_fn=None)
        with pytest.raises(SynthicError):
            strategy.generate(meta, None, Mock())


class TestEnumAndBasic:
    def test_enum_generate(self):
        class Color(Enum):
            RED = "red"

        strategy = EnumStrategy()
        column = Mock()
        column.type = SQLEnum(Color)
        column.type.enums = ["red"]
        context = Mock()
        context.random.choice.return_value = "red"
        assert strategy.supports(FieldMeta(name="c"), column) is True
        assert strategy.generate(FieldMeta(name="c"), column, context) == "red"

    def test_enum_without_column(self):
        strategy = EnumStrategy()
        assert strategy.supports(FieldMeta(name="c"), None) is False
        assert strategy.generate(FieldMeta(name="c"), None, Mock()) is None

    def test_basic_types(self):
        strategy = BasicTypeStrategy()
        context = Mock()
        context.faker.word.return_value = "abcde"
        context.faker.pyint.return_value = 9
        context.faker.pyfloat.return_value = 1.5
        context.faker.pybool.return_value = False

        assert (
            strategy.generate(
                FieldMeta(name="s", python_type=str), None, context
            )
            == "abcde"
        )
        assert (
            strategy.generate(
                FieldMeta(name="i", python_type=int), None, context
            )
            == 9
        )
        assert (
            strategy.generate(
                FieldMeta(name="f", python_type=float), None, context
            )
            == 1.5
        )
        assert (
            strategy.generate(
                FieldMeta(name="b", python_type=bool), None, context
            )
            is False
        )
        assert (
            strategy.generate(
                FieldMeta(name="x", python_type=object), None, context
            )
            is NULL
        )


class TestSelfReferenceStrategy:
    def test_returns_previous_key(self):
        strategy = SelfReferenceStrategy()
        meta = FieldMeta(
            name="parent_id", mode=FieldMode.SELF_REF, null_probability=0.0
        )
        context = Mock()
        context.random.random.return_value = 0.99
        context.random.choice.side_effect = lambda seq: seq[0]
        context.generated_values = {"parent_id": [10, 20]}
        assert strategy.generate(meta, None, context) == 10

    def test_returns_null_when_probability_is_one(self):
        strategy = SelfReferenceStrategy()
        meta = FieldMeta(
            name="parent_id", mode=FieldMode.SELF_REF, null_probability=1.0
        )
        context = Mock()
        context.random.random.return_value = 0.0
        assert strategy.generate(meta, None, context) is NULL

    def test_returns_null_when_previous_empty(self):
        strategy = SelfReferenceStrategy()
        meta = FieldMeta(
            name="parent_id", mode=FieldMode.SELF_REF, null_probability=0.0
        )
        context = Mock()
        context.random.random.return_value = 0.99
        context.generated_values = {"parent_id": []}
        assert strategy.generate(meta, None, context) is NULL


class TestRefrigeratorStrategy:
    def test_generate_requires_ref(self):
        strategy = RefrigeratorStrategy()
        meta = FieldMeta(
            name="user_id", mode=FieldMode.REFRIGERATOR, ref_spec=None
        )
        with pytest.raises(SynthicError, match="missing"):
            strategy.generate(meta, None, Mock())


class TestStrategyRegistry:
    def test_get_strategy_returns_strategy(self):
        registry = StrategyRegistry()
        meta = FieldMeta(name="test", mode=FieldMode.NULL)

        strategy = registry.get_strategy(meta, None)
        assert isinstance(strategy, NullStrategy)

    def test_get_strategy_uses_fallback(self):
        registry = StrategyRegistry()
        meta = FieldMeta(name="test", python_type=str)

        strategy = registry.get_strategy(meta, None)
        assert isinstance(strategy, BasicTypeStrategy)

    def test_get_strategy_raises_when_empty(self):
        registry = StrategyRegistry()
        registry._strategies = []
        with pytest.raises(SynthicError, match="No strategy"):
            registry.get_strategy(FieldMeta(name="x"), None)
