"""Integration tests against real PostgreSQL (hybrid fixture)."""

import logging

from synthic import Generator, field, self_reference
from tests.conftest import Category, Product, User


class TestGeneratorPersist:
    def test_save_orm(self, session):
        class UserGen(Generator):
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

        UserGen(how_many=5, seed=42).save(session, strategy="orm")
        assert session.query(User).count() == 5

    def test_bulk_insert(self, session):
        class ProductGen(Generator):
            __model__ = Product

            @field(provider="word")
            def name(self) -> str:
                pass

            @field(provider="pyfloat")
            def price(self) -> float:
                pass

            @field(provider="pyint")
            def category_id(self) -> int:
                pass

        ProductGen(how_many=100, seed=42).save(session, strategy="bulk", batch_size=25)
        assert session.query(Product).count() == 100

    def test_copy_insert(self, session):
        class ProductGen(Generator):
            __model__ = Product

            @field(provider="word")
            def name(self) -> str:
                pass

            @field(provider="pyfloat")
            def price(self) -> float:
                pass

            @field(provider="pyint")
            def category_id(self) -> int:
                pass

        ProductGen(how_many=5, seed=42).save(session, strategy="copy", batch_size=2)
        assert session.query(Product).count() == 5

    def test_dry_run_inserts_nothing(self, session, caplog):
        class ProductGen(Generator):
            __model__ = Product

            @field(provider="word")
            def name(self) -> str:
                pass

        with caplog.at_level(logging.INFO):
            ProductGen(how_many=5, seed=42).save(session, dry_run=True)

        assert "DRY-RUN" in caplog.text
        assert session.query(Product).count() == 0

    def test_self_reference_persists(self, session):
        class CategoryGen(Generator):
            __model__ = Category

            @field(provider="word")
            def name(self) -> str:
                pass

            @self_reference(null_probability=0.5)
            def parent_id(self) -> int:
                pass

        CategoryGen(how_many=10, seed=42).save(session, strategy="orm")
        assert session.query(Category).count() == 10
