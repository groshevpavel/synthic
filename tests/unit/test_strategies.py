"""Tests for generation strategies."""
import pytest
from unittest.mock import Mock
from synthic.strategies import (
    StrategyRegistry,
    NullStrategy,
    FakerStrategy,
    BasicTypeStrategy,
)
from synthic.fields import FieldMeta
from synthic.markers import FieldMode, NULL


class TestNullStrategy:
    def test_supports_null_mode(self):
        strategy = NullStrategy()
        meta = FieldMeta(name="test", mode=FieldMode.NULL)
        assert strategy.supports(meta, None) is True

    def test_supports_null_static(self):
        strategy = NullStrategy()
        meta = FieldMeta(name="test", static_value=NULL)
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
        context.faker = Mock()
        context.faker.name.return_value = "John Doe"

        result = strategy.generate(meta, None, context)
        assert result == "John Doe"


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
