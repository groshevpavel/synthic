"""Nullable fields roll NULL before the provider, from the seeded random source."""

from typing import Annotated

from sqlalchemy import Column, Integer, String
from sqlalchemy.orm import declarative_base

from synthic import Field, Generator

_Base = declarative_base()


class Note(_Base):
    __tablename__ = "null_notes"

    id = Column(Integer, primary_key=True)
    body = Column(String(40), nullable=True)
    title = Column(String(40), nullable=True)


class _Half(Generator):
    __model__ = Note
    body: Annotated[
        str, Field(provider="word", nullable=True, null_probability=0.5)
    ]


class _Never(Generator):
    __model__ = Note
    body: Annotated[str, Field(provider="word")]


class _FlagOff(Generator):
    __model__ = Note
    body: Annotated[
        str, Field(provider="word", nullable=False, null_probability=0.5)
    ]


def _nulls(gen: Generator, count: int) -> list[bool]:
    return [gen.generate_row()["body"] is None for _ in range(count)]


def test_null_probability_is_about_half_and_repeats_with_seed() -> None:
    first = _nulls(_Half(how_many=1000, seed=7), 1000)
    second = _nulls(_Half(how_many=1000, seed=7), 1000)
    assert first == second
    assert 400 <= sum(first) <= 600


def test_missing_nullable_flag_never_emits_null() -> None:
    assert not any(_nulls(_Never(how_many=50, seed=1), 50))
    assert not any(_nulls(_FlagOff(how_many=50, seed=1), 50))
