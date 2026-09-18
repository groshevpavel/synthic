"""Integration tests with real PostgreSQL."""
import pytest
from sqlalchemy import create_engine, Column, Integer, String, ForeignKey, Float
from sqlalchemy.orm import declarative_base, Session

from synthic import Generator, Refrigerator, field, self_reference

Base = declarative_base()


class Category(Base):
    __tablename__ = "test_categories"

    id = Column(Integer, primary_key=True)
    name = Column(String(100))
    parent_id = Column(Integer, ForeignKey("test_categories.id"), nullable=True)


class Product(Base):
    __tablename__ = "test_products"

    id = Column(Integer, primary_key=True)
    name = Column(String(100))
    price = Column(Float)
    category_id = Column(Integer, ForeignKey("test_categories.id"))


@pytest.fixture(scope="module")
def pg_engine():
    import os
    url = os.getenv("DATABASE_URL", "postgresql://synthic_test:synthic_test@localhost:5433/synthic_test")
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)


@pytest.fixture
def pg_session(pg_engine):
    connection = pg_engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection)
    yield session
    transaction.rollback()
    connection.close()


class TestIntegration:
    def test_simple_generation(self, pg_session):
        class CategoryGen(Generator):
            __model__ = Category
            name = field(provider="word")

        gen = CategoryGen(how_many=5, session=pg_session, seed=42)
        models = list(gen.yield_models())

        assert len(models) == 5
        assert all(isinstance(m.name, str) for m in models)
        assert all(len(m.name) > 0 for m in models)

    def test_dependency_resolution(self, pg_session):
        class ProductGen(Generator):
            __model__ = Product

            base_name = field(provider="word")

            @field(depends_on=["base_name"])
            def name(self) -> str:
                return f"Product: {self.base_name}"

            price = field(provider="pyfloat")
            category_id = field(provider="pyint")

        gen = ProductGen(how_many=5, session=pg_session)
        products = list(gen.yield_models())

        assert all(p.name.startswith("Product:") for p in products)

    def test_bulk_insert(self, pg_session):
        class ProductGen(Generator):
            __model__ = Product
            name = field(provider="word")
            price = field(provider="pyfloat")
            category_id = field(provider="pyint")

        gen = ProductGen(how_many=100, session=pg_session)
        gen.save(pg_session, strategy="bulk", batch_size=25)

        count = pg_session.query(Product).count()
        assert count == 100

    def test_dry_run(self, pg_session, caplog):
        class ProductGen(Generator):
            __model__ = Product
            name = field(provider="word")

        gen = ProductGen(how_many=5, session=pg_session)
        with caplog.at_level("INFO"):
            gen.save(pg_session, dry_run=True)

        assert "[DRY-RUN]" in caplog.text
        # Verify nothing was actually inserted
        count = pg_session.query(Product).count()
        assert count == 0

    def test_self_reference(self, pg_session):
        class CategoryGen(Generator):
            __model__ = Category
            name = field(provider="word")

            @self_reference(null_probability=0.5)
            def parent_id(self) -> int:
                pass

        # First create some root categories
        gen = CategoryGen(how_many=10, session=pg_session)
        categories = list(gen.yield_models())

        assert len(categories) == 10
