"""Ref(...) loads through the session passed to save()."""

from __future__ import annotations

from typing import Annotated

from sqlalchemy import Column, ForeignKey, Integer
from sqlalchemy.orm import Session

from synthic import Field, Generator, Ref
from tests.conftest import Base, Order, User


class DualOrder(Base):  # type: ignore[misc, valid-type]
    __tablename__ = "test_dual_orders"
    id = Column(Integer, primary_key=True)
    buyer_id = Column(Integer, ForeignKey("test_users.id"))
    seller_id = Column(Integer, ForeignKey("test_users.id"))


_SHARED_USERS = Ref(User.id, name="users", how_many=10)


class _DualGen(Generator):
    __model__ = DualOrder
    buyer_id: Annotated[int, _SHARED_USERS]
    seller_id: Annotated[int, _SHARED_USERS]


def test_ref_save_without_constructor_session(session: Session, sample_users: list[User]) -> None:
    class OrderGen(Generator):
        __model__ = Order
        user_id: Annotated[int, Ref(User.id, how_many=10)]
        amount: Annotated[float, Field(provider="pyfloat")]

    result = OrderGen(how_many=10, seed=1).save(session, strategy="orm")
    ids = {user.id for user in sample_users}
    orders = session.query(Order).all()
    assert result.rows == 10
    assert len(orders) == 10
    assert {order.user_id for order in orders} <= ids


def test_ref_streaming_save(session: Session, sample_users: list[User]) -> None:
    class OrderGen(Generator):
        __model__ = Order
        user_id: Annotated[int, Ref(User.id, mode="streaming", batch_size=1, how_many=10)]
        amount: Annotated[float, Field(provider="pyfloat")]

    OrderGen(how_many=3, seed=2).save(session, strategy="orm")
    ids = {user.id for user in sample_users}
    orders = session.query(Order).all()
    assert len(orders) == 3
    assert {order.user_id for order in orders} <= ids


def test_named_ref_shares_one_cursor_across_fields(session: Session, sample_users: list[User]) -> None:
    _DualGen(how_many=8, seed=3).save(session, strategy="orm")
    rows = session.query(DualOrder).all()
    ids = {user.id for user in sample_users}
    assert len(rows) == 8
    assert all(row.buyer_id == row.seller_id for row in rows)
    assert {row.buyer_id for row in rows} <= ids
