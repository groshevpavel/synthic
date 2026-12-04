"""Integration tests against real PostgreSQL (hybrid fixture)."""

import logging
from typing import Annotated

from synthic import Field, Generator, SelfRef
from tests.conftest import Category, Product, User


class TestGeneratorPersist:
    def test_save_orm(self, session):
        class UserGen(Generator):
            __model__ = User

            name: Annotated[str, Field(provider="name")]
            email: Annotated[str, Field(provider="email")]
            age: Annotated[int, Field(provider="pyint")]

        UserGen(how_many=5, seed=42).save(session, strategy="orm")
        assert session.query(User).count() == 5

    def test_bulk_insert(self, session):
        class ProductGen(Generator):
            __model__ = Product

            name: Annotated[str, Field(provider="word")]
            price: Annotated[float, Field(provider="pyfloat")]
            category_id: Annotated[int, Field(provider="pyint")]

        ProductGen(how_many=100, seed=42).save(
            session, strategy="bulk", batch_size=25
        )
        assert session.query(Product).count() == 100

    def test_copy_insert(self, session):
        class ProductGen(Generator):
            __model__ = Product

            name: Annotated[str, Field(provider="word")]
            price: Annotated[float, Field(provider="pyfloat")]
            category_id: Annotated[int, Field(provider="pyint")]

        ProductGen(how_many=5, seed=42).save(
            session, strategy="copy", batch_size=2
        )
        assert session.query(Product).count() == 5

    def test_dry_run_inserts_nothing(self, session, caplog):
        class ProductGen(Generator):
            __model__ = Product

            name: Annotated[str, Field(provider="word")]

        with caplog.at_level(logging.INFO):
            ProductGen(how_many=5, seed=42).save(session, dry_run=True)

        assert "DRY-RUN" in caplog.text
        assert session.query(Product).count() == 0

    def test_self_reference_persists(self, session):
        class CategoryGen(Generator):
            __model__ = Category

            name: Annotated[str, Field(provider="word")]

            parent_id: Annotated[int | None, SelfRef(null_probability=0.5)]

        CategoryGen(how_many=10, seed=42).save(session, strategy="orm")
        assert session.query(Category).count() == 10
