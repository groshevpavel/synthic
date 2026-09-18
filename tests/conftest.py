"""Pytest configuration and fixtures."""
import os
import pytest
from sqlalchemy import create_engine, Column, Integer, String, ForeignKey, Float
from sqlalchemy.orm import declarative_base, Session

DATABASE_URL = os.getenv(
    "DATABASE_URL", 
    "postgresql://synthic_test:synthic_test@localhost:5433/synthic_test"
)

Base = declarative_base()


class User(Base):
    __tablename__ = "test_users"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    email = Column(String(100), unique=True)
    age = Column(Integer)


class Order(Base):
    __tablename__ = "test_orders"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("test_users.id"))
    amount = Column(Float)
    description = Column(String)


@pytest.fixture(scope="session")
def engine():
    """Create database engine."""
    engine = create_engine(DATABASE_URL)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)


@pytest.fixture
def session(engine):
    """Create database session."""
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection)
    yield session
    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def existing_users(session):
    """Create some existing users for refrigerator tests."""
    users = [
        User(name=f"User {i}", email=f"user{i}@test.com", age=20+i)
        for i in range(10)
    ]
    session.add_all(users)
    session.commit()
    return users
