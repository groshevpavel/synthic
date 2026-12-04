"""Shared SQLAlchemy models. Live database fixtures live under tests/integration."""

from typing import Any, ClassVar

from sqlalchemy import ARRAY, Column, Date, Float, ForeignKey, Integer, String
from sqlalchemy.orm import declarative_base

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
    # No FK: generators under test emit random ints for this column.
    category_id = Column(Integer)


class DmNote(Base):
    __tablename__ = "test_notes"
    __table_args__: ClassVar[dict[str, Any]] = {"schema": "dm"}

    id = Column(Integer, primary_key=True)
    tags = Column(ARRAY(String))
    born = Column(Date)
