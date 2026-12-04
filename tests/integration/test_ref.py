"""Ref(...) loads through the session passed to save()."""

from __future__ import annotations

from typing import Annotated

import pytest
from sqlalchemy import Column, ForeignKey, Integer
from sqlalchemy.orm import Session

from synthic import Field, Generator, Ref
from synthic.exceptions import SynthicConfigError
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


def test_ref_save_without_constructor_session(
    session: Session, sample_users: list[User]
) -> None:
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
        user_id: Annotated[
            int, Ref(User.id, mode="streaming", batch_size=1, how_many=10)
        ]
        amount: Annotated[float, Field(provider="pyfloat")]

    OrderGen(how_many=3, seed=2).save(session, strategy="orm")
    ids = {user.id for user in sample_users}
    orders = session.query(Order).all()
    assert len(orders) == 3
    assert {order.user_id for order in orders} <= ids


def test_named_ref_shares_one_cursor_across_fields(
    session: Session, sample_users: list[User]
) -> None:
    _DualGen(how_many=8, seed=3).save(session, strategy="orm")
    rows = session.query(DualOrder).all()
    ids = {user.id for user in sample_users}
    assert len(rows) == 8
    assert all(row.buyer_id == row.seller_id for row in rows)
    assert {row.buyer_id for row in rows} <= ids


def test_streaming_non_unique_key_is_config_error(
    session: Session, sample_users: list[User]
) -> None:
    del sample_users

    class OrderGen(Generator):
        __model__ = Order
        user_id: Annotated[int, Ref(User.name, mode="streaming")]

    with pytest.raises(SynthicConfigError, match="unique"):
        OrderGen(how_many=1, seed=1).save(session)


def test_streaming_empty_source_writes_nothing(session: Session) -> None:
    class OrderGen(Generator):
        __model__ = Order
        user_id: Annotated[int, Ref(User.id, mode="streaming", how_many=10)]
        amount: Annotated[float, Field(provider="pyfloat")]

    result = OrderGen(how_many=4, seed=1).save(session)
    assert result.rows == 0
    assert session.query(Order).count() == 0


def test_streaming_nullable_key_is_config_error(
    session: Session, sample_users: list[User]
) -> None:
    del sample_users

    class OrderGen(Generator):
        __model__ = Order
        user_id: Annotated[int, Ref(User.email, mode="streaming")]

    with pytest.raises(SynthicConfigError, match="unique"):
        OrderGen(how_many=1, seed=1).save(session)


def test_streaming_how_many_limits_rows(
    session: Session, sample_users: list[User]
) -> None:
    class OrderGen(Generator):
        __model__ = Order
        user_id: Annotated[
            int, Ref(User.id, mode="streaming", how_many=2, batch_size=1)
        ]
        amount: Annotated[float, Field(provider="pyfloat")]

    result = OrderGen(how_many=5, seed=1).save(session)
    ids = {user.id for user in sample_users}
    orders = session.query(Order).all()
    assert result.rows == 2
    assert {order.user_id for order in orders} <= ids


class _AsyncMemoryOrder(Generator):
    __model__ = Order
    user_id: Annotated[int, Ref(User.id, mode="memory", how_many=10)]
    amount: Annotated[float, Field(provider="pyfloat")]


class _AsyncStreamOrder(Generator):
    __model__ = Order
    user_id: Annotated[int, Ref(User.id, mode="streaming", how_many=10)]
    amount: Annotated[float, Field(provider="pyfloat")]


@pytest.mark.parametrize("gen_cls", [_AsyncMemoryOrder, _AsyncStreamOrder])
async def test_async_save_loads_ref(
    async_session, gen_cls: type[Generator]
) -> None:
    async_session.add_all(
        [
            User(name="Alice", email="alice-async@test.com", age=30),
            User(name="Bob", email="bob-async@test.com", age=31),
            User(name="Charlie", email="charlie-async@test.com", age=32),
        ]
    )
    await async_session.commit()
    result = await gen_cls(how_many=3, seed=4).save(async_session)
    ids = {
        row[0]
        for row in (await async_session.execute(User.__table__.select())).all()
    }
    orders = (await async_session.execute(Order.__table__.select())).all()
    assert result.rows == 3
    assert {row.user_id for row in orders} <= ids
    await async_session.rollback()
