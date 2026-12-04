"""Schema is built when the generator class is defined."""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, ClassVar

import pytest

from synthic import Field, Generator, Ref, RowView, SelfRef, derived, field
from synthic.exceptions import SynthicConfigError
from tests.conftest import Category, User


def test_annotated_field_is_on_the_class_schema() -> None:
    class UserGen(Generator):
        __model__ = User
        name: Annotated[str, Field(provider="name")]

    meta = UserGen.__synthic_schema__.fields["name"]
    assert meta.provider == "name"
    assert UserGen.__synthic_schema__.order.index("name") == 0


def test_bare_types_use_default_faker_providers() -> None:
    from sqlalchemy import (
        Boolean,
        Column,
        Date,
        DateTime,
        Float,
        Integer,
        String,
    )
    from sqlalchemy.orm import declarative_base

    base = declarative_base()

    class Record(base):
        __tablename__ = "bare_provider_records"

        id = Column(Integer, primary_key=True)
        age = Column(Integer, nullable=False)
        score = Column(Float, nullable=False)
        ready = Column(Boolean, nullable=False)
        label = Column(String(20), nullable=False)
        created = Column(DateTime, nullable=False)
        born = Column(Date, nullable=False)

    class RecordGen(Generator):
        __model__ = Record
        age: int
        score: float
        ready: bool
        label: str
        created: datetime
        born: date

    row = RecordGen(how_many=1, seed=1).generate_row()
    assert row["age"] == 2201
    assert row["score"] == 33432.4801424265
    assert row["ready"] is False
    assert row["label"] == "listen"
    assert isinstance(row["created"], datetime)
    assert isinstance(row["born"], date)
    again = RecordGen(how_many=1, seed=1).generate_row()
    assert again == row


def test_bare_annotation_generates_without_type_error() -> None:
    class UserGen(Generator):
        __model__ = User
        name: Annotated[str, Field(provider="name")]
        email: Annotated[str, Field(provider="email")]
        age: int

    user = UserGen(how_many=1, seed=1).generate_model()
    assert isinstance(user.age, int)


def test_derived_body_is_called() -> None:
    class UserGen(Generator):
        __model__ = User
        name: Annotated[str, Field(provider="name")]

        @derived(depends_on=["name"])
        def email(self, row: RowView) -> str:
            return f"{row['name']}@example.com"

    user = UserGen(how_many=1, seed=1).generate_model()
    assert user.email == f"{user.name}@example.com"


def test_missing_column_is_config_error() -> None:
    with pytest.raises(SynthicConfigError, match="nope"):

        class UserGen(Generator):
            __model__ = User
            nope: Annotated[str, Field(provider="word")]


def test_unknown_depends_on_is_config_error() -> None:
    with pytest.raises(SynthicConfigError, match="missing"):

        class UserGen(Generator):
            __model__ = User
            name: Annotated[
                str, Field(provider="name", depends_on=("missing",))
            ]


def test_cycle_is_config_error() -> None:
    with pytest.raises(SynthicConfigError, match="[Cc]ircular"):

        class UserGen(Generator):
            __model__ = User
            name: Annotated[str, Field(provider="name", depends_on=("email",))]
            email: Annotated[str, Field(provider="email", depends_on=("name",))]


def _name() -> str:
    raise AssertionError("provider callable must not be invoked")


_name.__name__ = "name"


def test_callable_provider_is_normalized_and_not_called() -> None:
    class ByCallable(Generator):
        __model__ = User
        name: Annotated[str, Field(provider=_name)]

    class ByString(Generator):
        __model__ = User
        name: Annotated[str, Field(provider="name")]

    assert ByCallable.__synthic_schema__.fields["name"].provider == "name"
    left = ByCallable(how_many=1, seed=5).generate_model()
    right = ByString(how_many=1, seed=5).generate_model()
    assert left.name == right.name


def test_unknown_callable_provider_is_config_error() -> None:
    def not_a_faker_provider_zz() -> str:
        return "nope"

    with pytest.raises(SynthicConfigError, match="provider"):

        class UserGen(Generator):
            __model__ = User
            name: Annotated[str, Field(provider=not_a_faker_provider_zz)]


def test_invalid_locale_is_config_error() -> None:
    with pytest.raises(SynthicConfigError, match="locale"):

        class UserGen(Generator):
            __model__ = User
            name: Annotated[str, Field(provider="name", locale="xx_YY")]


def test_unknown_faker_provider_is_config_error() -> None:
    with pytest.raises(SynthicConfigError, match="provider"):

        class UserGen(Generator):
            __model__ = User
            name: Annotated[str, Field(provider="not_a_faker_provider_zz")]


def test_self_ref_without_pk_is_config_error() -> None:
    from sqlalchemy import Column, String
    from sqlalchemy.orm import declarative_base

    base = declarative_base()

    class Loose(base):  # type: ignore[misc, valid-type]
        __tablename__ = "loose_rows"
        label = Column(String(10), primary_key=True)
        extra = Column(String(10), primary_key=True)

    with pytest.raises(SynthicConfigError, match="primary key"):

        class LooseGen(Generator):
            __model__ = Loose
            label: Annotated[str, SelfRef()]


def test_fields_inherit_by_mro() -> None:
    class BaseGen(Generator):
        __model__ = User
        name: Annotated[str, Field(provider="name")]

    class ChildGen(BaseGen):
        email: Annotated[str, Field(provider="email", depends_on=("name",))]

    order = ChildGen.__synthic_schema__.order
    assert order.index("name") < order.index("email")


def test_self_ref_uses_previous_primary_keys() -> None:
    class TreeGen(Generator):
        __model__ = Category
        id: Annotated[int, Field(provider="pyint", unique=True)]
        name: Annotated[str, Field(provider="word")]
        parent_id: Annotated[int | None, SelfRef(null_probability=0.0)]

    rows = list(TreeGen(how_many=4, seed=3).yield_models())
    assert rows[0].parent_id is None
    assert rows[1].parent_id == rows[0].id
    assert rows[2].parent_id in {rows[0].id, rows[1].id}


def test_mixed_markers_are_config_error() -> None:
    with pytest.raises(SynthicConfigError, match="mixes"):

        class UserGen(Generator):
            __model__ = User
            name: Annotated[str, Field(provider="name", geo_type="point")]


def test_unsupported_geo_type_is_config_error() -> None:
    with pytest.raises(SynthicConfigError, match="geo_type"):

        class UserGen(Generator):
            __model__ = User
            name: Annotated[str, Field(geo_type="line")]


def test_unresolved_annotation_is_config_error() -> None:
    with pytest.raises(SynthicConfigError, match="annotations"):

        class UserGen(Generator):
            __model__ = User
            name: "NotARealType"  # noqa: F821, UP037


def test_empty_schema_still_records_primary_key() -> None:
    class OnlyModel(Generator):
        __model__ = User

    assert OnlyModel.__synthic_schema__.fields == {}
    assert OnlyModel.__synthic_schema__.pk_name == "id"


def test_classvar_and_plain_annotated_are_columns() -> None:
    from tests.conftest import Order

    class OrderGen(Generator):
        __model__ = Order
        label: ClassVar[str] = "kept"
        user_id: Annotated[int, "plain"]
        amount: Annotated[float, Field()]

    assert "label" not in OrderGen.__synthic_schema__.fields
    assert OrderGen.__synthic_schema__.fields["user_id"].mode.name == "DEFAULT"
    assert OrderGen.__synthic_schema__.fields["amount"].mode.name == "DEFAULT"


def test_legacy_field_decorator_is_collected() -> None:
    with pytest.warns(DeprecationWarning, match="deprecated"):

        class UserGen(Generator):
            __model__ = User

            @field(provider="name")
            def name(self) -> str:
                pass

    assert UserGen.__synthic_schema__.fields["name"].provider == "name"


def test_ref_annotation_is_a_refrigerator_field() -> None:
    from tests.conftest import Order

    class OrderGen(Generator):
        __model__ = Order
        user_id: Annotated[int, Ref(User.id, how_many=2)]

    meta = OrderGen.__synthic_schema__.fields["user_id"]
    assert meta.mode.name == "REFRIGERATOR"
    assert meta.ref_spec.how_many == 2


def test_derived_with_unresolvable_return_still_registers() -> None:
    class UserGen(Generator):
        __model__ = User
        name: Annotated[str, Field(provider="name")]

        @derived(depends_on=["name"])
        def email(self, row: RowView) -> "NotARealType":  # noqa: F821, UP037
            return f"{row['name']}@example.com"

    assert UserGen.__synthic_schema__.fields["email"].mode.name == "CALLABLE"


def test_row_view_missing_key() -> None:
    row = RowView({"name": "a"})
    assert row["name"] == "a"
    with pytest.raises(KeyError):
        row["missing"]
    assert list(row) == ["name"]
    assert len(row) == 1
