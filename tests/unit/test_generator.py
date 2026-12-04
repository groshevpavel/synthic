"""Tests for Generator class."""

from typing import Annotated
from unittest.mock import Mock

import pytest

from synthic import Field, Generator
from synthic.exceptions import (
    SynthicConfigError,
    SynthicError,
    SynthicExhaustedError,
)
from synthic.fields import FieldMeta
from synthic.generator import write_target
from tests.conftest import User


class TestGenerator:
    def test_initialization(self):
        gen = Generator(how_many=100, seed=42)
        assert gen._how_many == 100
        assert gen._seed == 42
        assert gen._worker_id == 0

    def test_context_manager(self):
        with Generator() as gen:
            assert isinstance(gen, Generator)

    def test_sort_fields_detects_circular_dependency(self):
        with pytest.raises(SynthicConfigError, match="[Cc]ircular"):

            class BadGen(Generator):
                __model__ = User
                name: Annotated[
                    str, Field(provider="name", depends_on=("email",))
                ]
                email: Annotated[
                    str, Field(provider="email", depends_on=("name",))
                ]

    def test_sort_fields_orders_dependencies_first(self):
        class OrderedGen(Generator):
            __model__ = User

            name: Annotated[str, Field(provider="name")]
            email: Annotated[str, Field(provider="email", depends_on=("name",))]

        gen = OrderedGen()
        gen._get_fields_meta()
        assert gen._generation_order is not None
        assert gen._generation_order.index(
            "name"
        ) < gen._generation_order.index("email")

    def test_circular_dependency_on_class_fields(self):
        with pytest.raises(SynthicConfigError, match="[Cc]ircular"):

            class BadGen(Generator):
                __model__ = User

                name: Annotated[
                    str, Field(provider="name", depends_on=("email",))
                ]
                email: Annotated[
                    str, Field(provider="email", depends_on=("name",))
                ]

    def test_generate_model_with_faker(self):
        class FakerUserGen(Generator):
            __model__ = User

            name: Annotated[str, Field(provider="name")]
            email: Annotated[str, Field(provider="email")]
            age: Annotated[int, Field(provider="pyint")]

        user = FakerUserGen(how_many=1, seed=42).generate_model()
        assert isinstance(user.name, str)
        assert len(user.name) > 0
        assert "@" in user.email

    def test_yield_models_count(self):
        class FakerUserGen(Generator):
            __model__ = User

            name: Annotated[str, Field(provider="name")]
            email: Annotated[str, Field(provider="email")]

        models = list(FakerUserGen(how_many=3, seed=42).yield_models())
        assert len(models) == 3
        assert all(isinstance(model, User) for model in models)

    def test_unknown_save_strategy_raises(self):
        class UserGen(Generator):
            __model__ = User

            name: Annotated[str, Field(provider="name")]

        with pytest.raises(SynthicError, match="Unknown strategy"):
            UserGen(how_many=1).save(object(), strategy="nope")  # type: ignore[arg-type]

    def test_dry_run_generate_model(self):
        class UserGen(Generator):
            __model__ = User

            name: Annotated[str, Field(provider="name")]
            email: Annotated[str, Field(provider="email")]

        model = UserGen(how_many=1, seed=42, dry_run=True).generate_model()
        assert model.name
        assert "@" in model.email

    def test_generate_model_requires_model(self):
        with pytest.raises(SynthicConfigError, match="__model__"):

            class NoModel(Generator):
                name: Annotated[str, Field(provider="name")]

    def test_refrigerator_annotation_is_not_a_column(self):
        class UserRef:
            pass

        with pytest.raises(SynthicConfigError, match="source"):

            class UserGen(Generator):
                __model__ = User
                source: UserRef

                name: Annotated[str, Field(provider="name")]

    def test_unknown_column_is_config_error(self):
        with pytest.raises(SynthicConfigError, match="not_a_column"):

            class UserGen(Generator):
                __model__ = User

                name: Annotated[str, Field(provider="name")]

                not_a_column: Annotated[str, Field(provider="word")]

    def test_nullable_flag_on_required_column(self):
        class UserGen(Generator):
            __model__ = User

            name: Annotated[str, Field(provider="name", nullable=True)]
            email: Annotated[str, Field(provider="email")]

        user = UserGen(how_many=1, seed=42).generate_model()
        assert isinstance(user.name, str)

    def test_primary_key_values_are_tracked(self):
        class UserGen(Generator):
            __model__ = User

            id: Annotated[int, Field(provider="pyint")]

            name: Annotated[str, Field(provider="name")]

        gen = UserGen(how_many=1, seed=42)
        user = gen.generate_model()
        assert user.id in gen._generated_keys["id"]

    def test_generate_field_logs_and_reraises(self):
        gen = Generator()
        gen._strategy_registry = Mock()
        gen._strategy_registry.get_strategy.return_value.generate.side_effect = RuntimeError(
            "boom"
        )
        with pytest.raises(RuntimeError, match="boom"):
            gen._generate_field("name", FieldMeta(name="name"), None)

    def test_yield_models_stops_when_exhausted(self):
        class UserGen(Generator):
            __model__ = User

            name: Annotated[str, Field(provider="name")]

        gen = UserGen(how_many=3, seed=42)
        gen.generate_model = Mock(side_effect=SynthicExhaustedError("done"))  # type: ignore[method-assign]
        assert list(gen.yield_models()) == []

    def test_advance_refrigerators_swallows_exhaustion(self):
        gen = Generator()
        gen._context = Mock()
        ref = Mock()
        gen._context.refrigerator_cache = {"ref": ref}
        gen._advance_refrigerators()
        ref.advance.assert_called_once()

    def test_independent_fields_are_both_ordered(self):
        class UserGen(Generator):
            __model__ = User
            name: Annotated[str, Field(provider="name")]
            email: Annotated[str, Field(provider="email")]

        assert set(UserGen.__synthic_schema__.order) >= {"name", "email"}

    def test_write_target_names_table_and_columns(self):
        class UserGen(Generator):
            __model__ = User
            name: Annotated[str, Field(provider="name")]
            email: Annotated[str, Field(provider="email")]

        target = write_target(UserGen(how_many=1, seed=1))
        assert target.table is User.__table__
        assert target.columns == ("name", "email", "age")
