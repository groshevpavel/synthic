"""D1: save() does not commit unless commit=True; rollback includes COPY."""

from __future__ import annotations

from sqlalchemy.orm import Session

from synthic import Generator, field
from tests.conftest import Product, User


class _UserGen(Generator):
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


class _ProductGen(Generator):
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


def _count(engine, model: type) -> int:
    with Session(engine) as other:
        return other.query(model).count()


def test_orm_save_without_commit_rolls_back(session, engine) -> None:
    result = _UserGen(how_many=3, seed=1).save(session, strategy="orm")
    assert result.rows == 3
    assert session.query(User).count() == 3
    session.rollback()
    assert _count(engine, User) == 0


def test_orm_save_commit_true_persists(session, engine) -> None:
    result = _UserGen(how_many=3, seed=2).save(session, strategy="orm", commit=True)
    assert result.rows == 3
    assert _count(engine, User) == 3


def test_bulk_save_without_commit_rolls_back(session, engine) -> None:
    _ProductGen(how_many=4, seed=3).save(session, strategy="bulk", batch_size=2)
    session.rollback()
    assert _count(engine, Product) == 0


def test_bulk_save_commit_true_persists(session, engine) -> None:
    _ProductGen(how_many=4, seed=4).save(session, strategy="bulk", batch_size=2, commit=True)
    assert _count(engine, Product) == 4


def test_copy_save_without_commit_rolls_back(session, engine) -> None:
    _ProductGen(how_many=5, seed=5).save(session, strategy="copy", batch_size=2)
    session.rollback()
    assert _count(engine, Product) == 0


def test_copy_save_commit_true_persists(session, engine) -> None:
    _ProductGen(how_many=5, seed=6).save(session, strategy="copy", batch_size=2, commit=True)
    assert _count(engine, Product) == 5
