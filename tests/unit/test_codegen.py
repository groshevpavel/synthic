"""Codegen turns mapped classes into Generator source. No database."""

import uuid

import pytest
from sqlalchemy import Column, Enum, ForeignKey, Integer, String
from sqlalchemy.orm import declarative_base

from synthic import Generator
from synthic.cli.emitter import emit_module
from synthic.exceptions import SynthicConfigError
from synthic.markers import FieldMode

_Base = declarative_base()


class User(_Base):
    __tablename__ = "codegen_users"

    id = Column(Integer, primary_key=True)
    email = Column(String(120), unique=True, nullable=False)


class Order(_Base):
    __tablename__ = "codegen_orders"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("codegen_users.id"), nullable=False)
    note = Column(String(50), nullable=True)
    status = Column(
        Enum("new", "paid", name="codegen_order_status"), nullable=False
    )


class Category(_Base):
    __tablename__ = "codegen_categories"

    id = Column(Integer, primary_key=True)
    parent_id = Column(
        Integer, ForeignKey("codegen_categories.id"), nullable=True
    )
    label = Column(String(40))


def test_codegen_turns_foreign_key_into_ref() -> None:
    source = emit_module("tests.unit.test_codegen")
    namespace: dict[str, object] = {}
    exec(source, namespace)
    order_gen = namespace["OrderGen"]
    user_id = order_gen.__synthic_schema__.fields["user_id"]  # type: ignore[attr-defined]
    assert user_id.mode is FieldMode.REFRIGERATOR
    assert "Ref(User.id)" in source


def test_codegen_turns_self_foreign_key_into_self_ref() -> None:
    source = emit_module("tests.unit.test_codegen")
    namespace: dict[str, object] = {}
    exec(source, namespace)
    parent_id = namespace["CategoryGen"].__synthic_schema__.fields["parent_id"]  # type: ignore[attr-defined]
    assert parent_id.mode is FieldMode.SELF_REF
    assert "SelfRef()" in source


def test_codegen_skips_autoincrement_primary_key() -> None:
    source = emit_module("tests.unit.test_codegen")
    assert "\n    id:" not in source
    assert "id =" not in source


def test_codegen_emits_primary_keys_the_database_does_not_fill() -> None:
    source = emit_module("tests.unit.codegen_keys")
    assert (
        "survey_name: Annotated[str, "
        'Field(provider="word", unique=True)]  # TODO: choose provider'
    ) in source
    assert "user_name: str\n" in source
    assert "org_id: int\n" in source
    assert "company_id:" not in source
    namespace: dict[str, object] = {}
    exec(source, namespace)
    survey_name = namespace["SurveyGen"].__synthic_schema__.fields[
        "survey_name"
    ]  # type: ignore[attr-defined]
    assert survey_name.unique is True


def test_codegen_marks_unique_and_guessed_provider() -> None:
    source = emit_module("tests.unit.test_codegen")
    assert (
        'email: Annotated[str, Field(provider="email", unique=True)]  # TODO: review'
        in source
    )


def test_codegen_uses_word_when_provider_is_unknown() -> None:
    source = emit_module("tests.unit.test_codegen")
    assert (
        'label: Annotated[str, Field(provider="word", nullable=True, null_probability=0.1)]  # TODO: choose provider'
    ) in source
    namespace: dict[str, object] = {}
    exec(source, namespace)
    category = namespace["CategoryGen"]
    assert issubclass(category, Generator)
    gen = category(how_many=200, seed=1)
    rows = [gen.generate_row()["label"] is None for _ in range(200)]
    assert any(rows)


def test_codegen_emits_enum_as_bare_annotation() -> None:
    source = emit_module("tests.unit.test_codegen")
    assert "status: str\n" in source
    assert "status: Annotated" not in source


def test_codegen_orders_classes_by_foreign_keys() -> None:
    source = emit_module("tests.unit.test_codegen")
    assert source.index("class UserGen") < source.index("class OrderGen")


def test_codegen_uses_attribute_name_in_ref() -> None:
    source = emit_module("tests.unit.codegen_attr")
    assert "Ref(Account.id)" in source
    assert "Ref(Account.account_id)" not in source
    namespace: dict[str, object] = {}
    exec(source, namespace)
    ledger = namespace["LedgerGen"]
    assert (
        ledger.__synthic_schema__.fields["account_id"].mode
        is FieldMode.REFRIGERATOR
    )


def test_codegen_emits_typed_providers() -> None:
    source = emit_module("tests.unit.codegen_types")
    assert "from datetime import date, datetime" in source
    assert "created: datetime\n" in source
    assert "born: date\n" in source
    assert "note: str\n" in source
    assert (
        'payload: Annotated[dict, Field(json_schema={"value": "word"})]  # TODO: review'
        in source
    )
    assert (
        "tags: Annotated[list, Field(array_length=3)]  # TODO: review" in source
    )
    assert (
        'phone: Annotated[str, Field(provider="phone_number")]  # TODO: review'
        in source
    )
    assert "is_active: int\n" in source
    assert (
        'is_ready: Annotated[bool, Field(provider="pybool")]  # TODO: review'
        in source
    )
    namespace: dict[str, object] = {}
    exec(source, namespace)
    assert "EventGen" in namespace


def test_codegen_rejects_composite_foreign_key() -> None:
    with pytest.raises(SynthicConfigError, match="composite"):
        emit_module("tests.unit.codegen_composite")


def test_codegen_rejects_foreign_key_outside_the_module() -> None:
    with pytest.raises(SynthicConfigError, match="not imported"):
        emit_module("tests.unit.codegen_outside")


def test_codegen_warns_when_parent_model_is_missing(capsys) -> None:
    source = emit_module("tests.unit.codegen_outside", on_missing_parent="warn")
    assert "class InvoiceGen" in source
    assert "UserGen" not in source
    assert (
        'user_id: Annotated[int, Field(provider="pyint")]  # TODO: parent model not imported'
        in source
    )
    err = capsys.readouterr().err
    assert "Traceback" not in err
    assert err.startswith("synthic:")
    assert "user_id" in err
    assert "not imported" in err


def test_codegen_includes_parent_from_another_module() -> None:
    source = emit_module("tests.unit.codegen_fk_child")
    assert source.index("class CompanyGen") < source.index("class PhoneGen")
    assert "Ref(Company.id)" in source
    assert (
        "phone_number: Annotated[str, "
        'Field(provider="word", unique=True)]  # TODO: choose provider'
    ) in source
    namespace: dict[str, object] = {}
    exec(source, namespace)
    company_id = namespace["PhoneGen"].__synthic_schema__.fields["company_id"]  # type: ignore[attr-defined]
    assert company_id.mode is FieldMode.REFRIGERATOR


def test_codegen_resolves_schema_table_foreign_key_without_schema() -> None:
    source = emit_module(
        "tests.unit.codegen_schema_fk", on_missing_parent="warn"
    )
    assert "Ref(Survey.survey_name)" in source
    assert source.index("class SurveyGen") < source.index("class SampleGen")
    namespace: dict[str, object] = {}
    exec(source, namespace)
    survey_name = namespace["SampleGen"].__synthic_schema__.fields[
        "survey_name"
    ]  # type: ignore[attr-defined]
    assert survey_name.mode is FieldMode.REFRIGERATOR


def test_codegen_unresolved_schema_foreign_key_still_errors() -> None:
    with pytest.raises(SynthicConfigError, match="ghost_id"):
        emit_module("tests.unit.codegen_schema_fk")


def test_codegen_primary_keys_are_never_null() -> None:
    source = emit_module("tests.unit.codegen_keys")
    assert (
        "alias: Annotated[str, "
        'Field(provider="word", unique=True)]  # TODO: choose provider'
    ) in source
    assert "alias" in source
    assert "null_probability=0.1)]  # TODO: choose provider\n\n" not in source
    namespace: dict[str, object] = {}
    exec(source, namespace)
    alias = namespace["AliasGen"].__synthic_schema__.fields["alias"]  # type: ignore[attr-defined]
    assert alias.nullable is not True


def test_codegen_emits_uuid_columns_bare_with_import() -> None:
    source = emit_module("tests.unit.codegen_uuid")
    assert "from uuid import UUID" in source
    assert "trace: UUID\n" in source
    assert "id:" not in source
    namespace: dict[str, object] = {}
    exec(source, namespace)
    gen = namespace["TicketGen"](how_many=3, seed=1)
    value = gen.generate_row()["trace"]
    assert isinstance(value, str)
    assert isinstance(uuid.UUID(value), uuid.UUID)
