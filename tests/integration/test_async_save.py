"""AsyncGenerator save: same D1 contract on AsyncSession."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from synthic import AsyncGenerator, Generator, field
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


async def _count(session: AsyncSession, model: type) -> int:
    value = await session.scalar(select(func.count()).select_from(model))
    return int(value or 0)


async def test_async_orm_without_commit_rolls_back(async_session) -> None:
    result = await AsyncGenerator(_UserGen(how_many=3, seed=11)).save(async_session, strategy="orm")
    assert result.rows == 3
    assert await _count(async_session, User) == 3
    await async_session.rollback()
    other = AsyncSession(async_session.bind)
    try:
        assert await _count(other, User) == 0
    finally:
        await other.close()


async def test_async_orm_commit_true_persists(async_session) -> None:
    result = await AsyncGenerator(_UserGen(how_many=3, seed=12)).save(async_session, strategy="orm", commit=True)
    assert result.rows == 3
    other = AsyncSession(async_session.bind)
    try:
        assert await _count(other, User) == 3
    finally:
        await other.close()


async def test_async_copy_without_commit_rolls_back(async_session) -> None:
    await AsyncGenerator(_ProductGen(how_many=4, seed=13)).save(async_session, strategy="copy", batch_size=2)
    await async_session.rollback()
    other = AsyncSession(async_session.bind)
    try:
        assert await _count(other, Product) == 0
    finally:
        await other.close()


async def test_async_copy_commit_true_persists(async_session) -> None:
    result = await AsyncGenerator(_ProductGen(how_many=4, seed=14)).save(
        async_session, strategy="copy", batch_size=2, commit=True
    )
    assert result.rows == 4
    other = AsyncSession(async_session.bind)
    try:
        assert await _count(other, Product) == 4
    finally:
        await other.close()
