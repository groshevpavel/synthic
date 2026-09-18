"""Tests for Generator"""
import pytest
from sqlalchemy import inspect
from synthic import Generator, field, NULL, SynticError
from conftest import User, Order, SimpleUserGen, FakerUserGen, DependentGen


class TestGeneratorBasic:
    def test_simple_generation(self, session):
        gen = SimpleUserGen(how_many=5)
        user = gen.generate_model()

        assert user.name == "Static Name"
        assert user.email == "static@test.com"
        assert user.age == 25

    def test_faker_generation(self, session):
        gen = FakerUserGen(how_many=5, seed=42)
        user = gen.generate_model()

        assert isinstance(user.name, str)
        assert len(user.name) > 0
        assert "@" in user.email

    def test_yield_models(self, session):
        gen = SimpleUserGen(how_many=3)
        models = list(gen.yield_models())

        assert len(models) == 3
        assert all(isinstance(m, User) for m in models)

    def test_save_orm(self, session):
        gen = SimpleUserGen(how_many=5)
        gen.save(session, strategy="orm")

        count = session.query(User).count()
        assert count == 5


class TestGeneratorDependencies:
    def test_topological_sort(self, session):
        gen = DependentGen(how_many=1, seed=42)
        user = gen.generate_model()

        assert user.email.startswith(user.first_name.lower())
        assert "Jr." in user.name

    def test_circular_dependency(self, session):
        class BadGen(Generator):
            __model__ = User

            @field(depends_on=["email"])
            def name(self) -> str:
                return self.email

            @field(depends_on=["name"])
            def email(self) -> str:
                return self.name

        with pytest.raises(SynticError):
            gen = BadGen(how_many=1)
            gen.generate_model()


class TestGeneratorBulk:
    def test_bulk_insert(self, session):
        gen = SimpleUserGen(how_many=100)
        gen.save(session, strategy="bulk", batch_size=10)

        assert session.query(User).count() == 100

    def test_dry_run(self, session, caplog):
        gen = SimpleUserGen(how_many=3)

        import logging
        with caplog.at_level(logging.INFO):
            gen.save(session, dry_run=True)

        assert "DRY-RUN" in caplog.text
        assert session.query(User).count() == 0


class TestGeneratorTypes:
    def test_null_handling(self, session):
        class NullableGen(Generator):
            __model__ = User
            name = "Test"
            email = NULL
            age = 25

        gen = NullableGen(how_many=1)
        user = gen.generate_model()
        assert user.email is None
