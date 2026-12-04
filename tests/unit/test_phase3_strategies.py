"""Ref cursors, contrib strategies, and register_strategy."""

from __future__ import annotations

import importlib
from typing import Annotated
from unittest.mock import Mock

import pytest
from faker import Faker
from sqlalchemy import Column, Integer, String
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import declarative_base

from synthic import Field, Generator, Ref, register_strategy
from synthic.context import GenerationContext
from synthic.exceptions import SynthicConfigError
from synthic.fields import FieldMeta
from synthic.markers import FieldMode
from synthic.random import RandomSource
from synthic.sources.base import RowCursor
from synthic.strategies import RefrigeratorStrategy, StrategyRegistry
from synthic.strategies.contrib.array import ArrayStrategy
from synthic.strategies.contrib.geo import GeoStrategy
from synthic.strategies.contrib.jsonb import JsonStrategy
from tests.conftest import User

_Base = declarative_base()


class TwoFk(_Base):  # type: ignore[misc, valid-type]
    __tablename__ = "phase4_two_fk"
    id = Column(Integer, primary_key=True)
    buyer_id = Column(Integer)
    seller_id = Column(Integer)


class Bag(_Base):  # type: ignore[misc, valid-type]
    __tablename__ = "phase3_bags"
    id = Column(Integer, primary_key=True)
    tags = Column(ARRAY(Integer))
    payload = Column(String)


def _context() -> GenerationContext:
    return GenerationContext(random=RandomSource(seed=1), faker=Faker(), seed=1)


def test_unnamed_memory_refs_diverge_but_replay(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _fill(cursor: RowCursor) -> None:
        cursor._data = [(1,), (2,), (3,), (4,)]

    monkeypatch.setattr(RowCursor, "load", _fill)

    class TwoGen(Generator):
        __model__ = TwoFk
        buyer_id: Annotated[int, Ref(User.id, mode="memory", how_many=10)]
        seller_id: Annotated[int, Ref(User.id, mode="memory", how_many=10)]

    def pairs(seed: int) -> list[tuple[int, int]]:
        gen = TwoGen(how_many=8, seed=seed, session=Mock())
        return [
            (row.buyer_id, row.seller_id)
            for row in (gen.generate_model() for _ in range(8))
        ]

    first = pairs(7)
    buyers = [left for left, _right in first]
    sellers = [right for _left, right in first]
    assert buyers != sellers
    assert pairs(7) == first


def test_named_ref_object_shares_one_cursor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(RowCursor, "get_value", lambda self, name: 7)
    shared = Ref(User.id, name="users", how_many=4)
    other = Ref(User.id, name="users", how_many=4)
    ctx = _context()
    ctx.owner = object()
    strategy = RefrigeratorStrategy()
    left = FieldMeta(
        name="user_id", mode=FieldMode.REFRIGERATOR, ref_spec=shared
    )
    right = FieldMeta(
        name="owner_id", mode=FieldMode.REFRIGERATOR, ref_spec=shared
    )
    separate = FieldMeta(
        name="user_id", mode=FieldMode.REFRIGERATOR, ref_spec=other
    )
    assert strategy.generate(left, None, ctx) == 7
    assert strategy.generate(right, None, ctx) == 7
    assert strategy.generate(separate, None, ctx) == 7
    assert not hasattr(shared, "_cursor")
    assert (
        ctx.refrigerator_cache[id(shared)]
        is not ctx.refrigerator_cache[id(other)]
    )
    assert ctx.refrigerator_cache[id(shared)]._how_many == 4


def test_named_ref_cursor_does_not_outlive_the_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(RowCursor, "get_value", lambda self, name: 7)
    shared = Ref(User.id, name="users", how_many=4)
    strategy = RefrigeratorStrategy()
    meta = FieldMeta(
        name="user_id", mode=FieldMode.REFRIGERATOR, ref_spec=shared
    )
    first = _context()
    first.owner = object()
    second = _context()
    second.owner = object()
    strategy.generate(meta, None, first)
    strategy.generate(meta, None, second)
    assert (
        first.refrigerator_cache[id(shared)]
        is not second.refrigerator_cache[id(shared)]
    )


def test_unnamed_refs_are_per_field(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(RowCursor, "get_value", lambda self, name: 1)
    ref = Ref(User.id, how_many=3)
    ctx = _context()
    ctx.owner = object()
    strategy = RefrigeratorStrategy()
    user_id = FieldMeta(
        name="user_id", mode=FieldMode.REFRIGERATOR, ref_spec=ref
    )
    owner_id = FieldMeta(
        name="owner_id", mode=FieldMode.REFRIGERATOR, ref_spec=ref
    )
    strategy.generate(user_id, None, ctx)
    strategy.generate(owner_id, None, ctx)
    left = ctx.refrigerator_cache[(type(ctx.owner), "user_id")]
    right = ctx.refrigerator_cache[(type(ctx.owner), "owner_id")]
    assert left is not right


def test_register_strategy_runs_before_fallback() -> None:
    class OnlyCustom:
        def supports(self, meta: FieldMeta, column: object) -> bool:
            del column
            return meta.name == "zzz_custom"

        def generate(
            self, meta: FieldMeta, column: object, context: GenerationContext
        ) -> str:
            del meta, column, context
            return "custom"

    register_strategy(OnlyCustom())
    registry = StrategyRegistry()
    value = registry.get_strategy(FieldMeta(name="zzz_custom"), None).generate(
        FieldMeta(name="zzz_custom"), None, _context()
    )
    assert value == "custom"
    plain = FieldMeta(name="age", python_type=int)
    assert not isinstance(registry.get_strategy(plain, None), OnlyCustom)


def test_array_length_requires_array_column() -> None:
    with pytest.raises(SynthicConfigError, match="ARRAY"):

        class UserGen(Generator):
            __model__ = User
            name: Annotated[str, Field(array_length=3)]


def test_array_values_use_item_type() -> None:
    class BagGen(Generator):
        __model__ = Bag
        tags: Annotated[list[int], Field(array_length=3)]

    row = BagGen(how_many=1, seed=2).generate_model()
    assert len(row.tags) == 3
    assert all(isinstance(item, int) for item in row.tags)


def test_unknown_json_provider_is_config_error() -> None:
    with pytest.raises(SynthicConfigError, match="ctiy"):

        class BagGen(Generator):
            __model__ = Bag
            payload: Annotated[
                str,
                Field(json_schema={"city": "ctiy", "nested": {"word": "word"}}),
            ]


def test_json_schema_builds_nested_dict() -> None:
    class BagGen(Generator):
        __model__ = Bag
        payload: Annotated[
            str, Field(json_schema={"city": "city", "nested": {"word": "word"}})
        ]

    row = BagGen(how_many=1, seed=2).generate_model()
    assert isinstance(row.payload["city"], str)
    assert isinstance(row.payload["nested"]["word"], str)


def test_geo_without_extra_is_config_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import types

    real = importlib.import_module

    def _blocked(name: str, package: str | None = None) -> object:
        if name == "geoalchemy2":
            return types.ModuleType("geoalchemy2")
        if name == "shapely":
            raise ImportError(name)
        return real(name, package)

    monkeypatch.setattr(importlib, "import_module", _blocked)
    with pytest.raises(SynthicConfigError, match="postgres extra"):

        class UserGen(Generator):
            __model__ = User
            name: Annotated[str, Field(geo_type="point")]


def test_geo_point_and_polygon_are_wkt() -> None:
    pytest.importorskip("shapely")
    strategy = GeoStrategy()
    point = strategy.generate(
        FieldMeta(name="loc", mode=FieldMode.GEO, geo_type="point"),
        None,
        _context(),
    )
    polygon = strategy.generate(
        FieldMeta(name="loc", mode=FieldMode.GEO, geo_type="polygon"),
        None,
        _context(),
    )
    assert point.startswith("POINT")
    assert polygon.startswith("POLYGON")


def test_array_strategy_direct() -> None:
    strategy = ArrayStrategy()
    ctx = _context()
    strings = strategy.generate(
        FieldMeta(
            name="tags", mode=FieldMode.ARRAY, array_length=2, python_type=str
        ),
        None,
        ctx,
    )
    floats = strategy.generate(
        FieldMeta(
            name="tags", mode=FieldMode.ARRAY, array_length=1, python_type=float
        ),
        None,
        ctx,
    )
    flags = strategy.generate(
        FieldMeta(
            name="tags", mode=FieldMode.ARRAY, array_length=1, python_type=bool
        ),
        None,
        ctx,
    )
    assert len(strings) == 2
    assert isinstance(floats[0], float)
    assert isinstance(flags[0], bool)


def test_ref_unique_and_query(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(RowCursor, "get_value", lambda self, name: 3)
    ref = Ref(User.id, unique=True, query=lambda query: query, how_many=2)
    ctx = _context()
    ctx.owner = object()
    meta = FieldMeta(name="user_id", mode=FieldMode.REFRIGERATOR, ref_spec=ref)
    assert RefrigeratorStrategy().generate(meta, None, ctx) == 3
    cursor = ctx.refrigerator_cache[(type(ctx.owner), "user_id")]
    assert cursor._unique_only is True


def test_json_strategy_direct() -> None:
    strategy = JsonStrategy()
    meta = FieldMeta(
        name="payload",
        mode=FieldMode.JSON_BUILDER,
        json_schema={"word": "word"},
    )
    value = strategy.generate(meta, None, _context())
    assert "word" in value
