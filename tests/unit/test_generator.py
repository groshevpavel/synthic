"""Tests for Generator class."""

from unittest.mock import Mock

import pytest

from synthic import Generator, Refrigerator, field
from synthic.exceptions import SynthicDependencyError, SynthicError, SynthicExhaustedError
from synthic.fields import FieldMeta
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
        class BadGen(Generator):
            pass

        gen = BadGen()
        meta = {
            "a": MockMeta(depends_on=("b",)),
            "b": MockMeta(depends_on=("a",)),
        }

        with pytest.raises(SynthicDependencyError):
            gen._sort_fields(meta)

    def test_sort_fields_orders_dependencies_first(self):
        class OrderedGen(Generator):
            __model__ = User

            @field(provider="name")
            def name(self) -> str:
                pass

            @field(provider="email", depends_on=["name"])
            def email(self) -> str:
                pass

        gen = OrderedGen()
        gen._get_fields_meta()
        assert gen._generation_order is not None
        assert gen._generation_order.index("name") < gen._generation_order.index("email")

    def test_circular_dependency_on_class_fields(self):
        class BadGen(Generator):
            __model__ = User

            @field(provider="name", depends_on=["email"])
            def name(self) -> str:
                pass

            @field(provider="email", depends_on=["name"])
            def email(self) -> str:
                pass

        with pytest.raises(SynthicDependencyError):
            BadGen(how_many=1)._get_fields_meta()

    def test_generate_model_with_faker(self):
        class FakerUserGen(Generator):
            __model__ = User

            @field(provider="name")
            def name(self) -> str:
                pass

            @field(provider="email")
            def email(self) -> str:
                pass

            @field(provider="pyint")
            def age(self) -> int:
                pass

        user = FakerUserGen(how_many=1, seed=42).generate_model()
        assert isinstance(user.name, str)
        assert len(user.name) > 0
        assert "@" in user.email

    def test_yield_models_count(self):
        class FakerUserGen(Generator):
            __model__ = User

            @field(provider="name")
            def name(self) -> str:
                pass

            @field(provider="email")
            def email(self) -> str:
                pass

        models = list(FakerUserGen(how_many=3, seed=42).yield_models())
        assert len(models) == 3
        assert all(isinstance(model, User) for model in models)

    def test_unknown_save_strategy_raises(self):
        class UserGen(Generator):
            __model__ = User

            @field(provider="name")
            def name(self) -> str:
                pass

        with pytest.raises(SynthicError, match="Unknown strategy"):
            UserGen(how_many=1).save(object(), strategy="nope")  # type: ignore[arg-type]

    def test_dry_run_generate_model(self):
        class UserGen(Generator):
            __model__ = User

            @field(provider="name")
            def name(self) -> str:
                pass

            @field(provider="email")
            def email(self) -> str:
                pass

        model = UserGen(how_many=1, seed=42, dry_run=True).generate_model()
        assert model.name
        assert "@" in model.email

    def test_generate_model_requires_model(self):
        class NoModel(Generator):
            @field(provider="name")
            def name(self) -> str:
                pass

        with pytest.raises(SynthicError):
            NoModel(how_many=1).generate_model()

    def test_refrigerator_annotation_is_collected(self):
        class UserRef(Refrigerator):
            pass

        class UserGen(Generator):
            __model__ = User
            source: UserRef

            @field(provider="name")
            def name(self) -> str:
                pass

        meta = UserGen()._get_fields_meta()
        assert meta["source"].mode.value  # collected
        from synthic.markers import FieldMode

        assert meta["source"].mode == FieldMode.REFRIGERATOR
        assert meta["source"].source is UserRef

    def test_skips_fields_not_on_model(self):
        class UserGen(Generator):
            __model__ = User

            @field(provider="name")
            def name(self) -> str:
                pass

            @field(provider="word")
            def not_a_column(self) -> str:
                pass

        user = UserGen(how_many=1, seed=42).generate_model()
        assert isinstance(user.name, str)
        assert not hasattr(User, "not_a_column")

    def test_nullable_flag_on_required_column(self):
        class UserGen(Generator):
            __model__ = User

            @field(provider="name", nullable=True)
            def name(self) -> str:
                pass

            @field(provider="email")
            def email(self) -> str:
                pass

        user = UserGen(how_many=1, seed=42).generate_model()
        assert isinstance(user.name, str)

    def test_primary_key_values_are_tracked(self):
        class UserGen(Generator):
            __model__ = User

            @field(provider="pyint")
            def id(self) -> int:
                pass

            @field(provider="name")
            def name(self) -> str:
                pass

        gen = UserGen(how_many=1, seed=42)
        user = gen.generate_model()
        assert user.id in gen._generated_keys["id"]

    def test_generate_field_logs_and_reraises(self):
        gen = Generator()
        gen._strategy_registry = Mock()
        gen._strategy_registry.get_strategy.return_value.generate.side_effect = RuntimeError("boom")
        with pytest.raises(RuntimeError, match="boom"):
            gen._generate_field("name", FieldMeta(name="name"), None)

    def test_yield_models_stops_when_exhausted(self):
        class UserGen(Generator):
            __model__ = User

            @field(provider="name")
            def name(self) -> str:
                pass

        gen = UserGen(how_many=3, seed=42)
        gen.generate_model = Mock(side_effect=SynthicExhaustedError("done"))  # type: ignore[method-assign]
        assert list(gen.yield_models()) == []

    def test_advance_refrigerators_swallows_exhaustion(self):
        gen = Generator()
        gen._context = Mock()
        ref = Mock()
        ref.get_next.side_effect = SynthicExhaustedError("empty")
        gen._context.refrigerator_cache = {"ref": ref}
        gen._advance_refrigerators()
        ref.get_next.assert_called_once()

    def test_sort_appends_disconnected_names(self):
        gen = Generator()
        meta = {
            "a": MockMeta(depends_on=()),
            "orphan": MockMeta(depends_on=()),
        }
        gen._sort_fields(meta)
        assert gen._generation_order is not None
        assert set(gen._generation_order) >= {"a", "orphan"}


class MockMeta:
    def __init__(self, depends_on=()):
        self.depends_on = depends_on
