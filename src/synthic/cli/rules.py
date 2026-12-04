"""Turn one column into a Generator annotation."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import ARRAY, JSON, Column, Date, DateTime, Enum, ForeignKey
from sqlalchemy.exc import NoReferencedTableError

from ..exceptions import SynthicConfigError

NULL_PROBABILITY = 0.1
DEFAULT_ARRAY_LENGTH = 3


class _MissingParent:
    """A foreign key whose mapped class is not in the registry."""


_MISSING = _MissingParent()

_NAME_PROVIDERS = {
    "age": "pyint",
    "city": "city",
    "company": "company",
    "country": "country",
    "email": "email",
    "first_name": "first_name",
    "last_name": "last_name",
    "name": "name",
    "phone": "phone_number",
    "slug": "slug",
    "title": "sentence",
    "url": "url",
    "username": "user_name",
}
_TYPE_PROVIDERS = {
    int: "pyint",
    float: "pyfloat",
    bool: "pybool",
    uuid.UUID: "uuid4",
}
_TYPE_NAMES = {
    str: "str",
    int: "int",
    float: "float",
    bool: "bool",
    uuid.UUID: "UUID",
}


def parent_model(
    column: Column[Any],
    by_table: dict[Any, type[Any]],
    *,
    on_missing_parent: str = "error",
    warnings: list[str] | None = None,
) -> type[Any] | _MissingParent | None:
    foreign_keys = list(column.foreign_keys)
    if len(foreign_keys) != 1:
        return None

    foreign_key = foreign_keys[0]
    constraint = foreign_key.constraint
    if constraint is None or len(constraint.columns) != 1:
        raise SynthicConfigError(
            f"Column {column.name!r} has a composite foreign key"
        )

    try:
        target = foreign_key.column
    except NoReferencedTableError as exc:
        fallback = _target_in_referring_schema(column, foreign_key)
        if fallback is None:
            return _missing_parent(
                column,
                on_missing_parent=on_missing_parent,
                warnings=warnings,
                cause=exc,
            )
        target = fallback

    parent = by_table.get(target.table)
    if parent is None:
        return _missing_parent(
            column, on_missing_parent=on_missing_parent, warnings=warnings
        )

    return parent


def _target_in_referring_schema(
    column: Column[Any], foreign_key: ForeignKey
) -> Column[Any] | None:
    schema = column.table.schema
    if schema is None:
        return None
    table_name, _, column_name = foreign_key.target_fullname.rpartition(".")
    table = column.table.metadata.tables.get(f"{schema}.{table_name}")
    if table is None:
        return None
    return table.columns.get(column_name)


def _ref_target(column: Column[Any]) -> Column[Any]:
    foreign_key = next(iter(column.foreign_keys))
    try:
        return foreign_key.column
    except NoReferencedTableError:
        target = _target_in_referring_schema(column, foreign_key)
        if target is None:
            raise SynthicConfigError(
                f"Column {column.name!r} has an unresolvable foreign key"
            ) from None
        return target


def _missing_parent(
    column: Column[Any],
    *,
    on_missing_parent: str,
    warnings: list[str] | None,
    cause: Exception | None = None,
) -> _MissingParent:
    message = f"Column {column.name!r} references a model that is not imported"
    if on_missing_parent == "warn":
        if warnings is not None and message not in warnings:
            warnings.append(message)
        return _MISSING

    raise SynthicConfigError(message) from cause


def render_column(
    column: Column[Any],
    by_table: dict[Any, type[Any]],
    model: type[Any],
    *,
    on_missing_parent: str = "error",
    warnings: list[str] | None = None,
) -> str | None:
    if column is column.table.autoincrement_column:
        return None

    parent = parent_model(
        column,
        by_table,
        on_missing_parent=on_missing_parent,
        warnings=warnings,
    )
    if isinstance(parent, _MissingParent):
        return _render_value(
            column,
            _python_name(column),
            comment="parent model not imported",
        )
    if parent is model:
        return f"{column.name}: Annotated[{_python_name(column)}, SelfRef()]"
    if parent is not None:
        attr = _attribute_name(parent, _ref_target(column))
        return f"{column.name}: Annotated[{_python_name(column)}, Ref({parent.__name__}.{attr})]"

    special = _render_special(column)
    if special is not None:
        return special

    if isinstance(column.type, Enum):
        return f"{column.name}: {_python_name(column)}"

    return _render_value(column, _python_name(column))


def _attribute_name(parent: type[Any], column: Column[Any]) -> str:
    for prop in parent.__mapper__.column_attrs:
        for attr_column in prop.columns:
            if (
                attr_column.name == column.name
                and attr_column.table.name == column.table.name
            ):
                return str(prop.key)

    return str(column.name)


def _render_special(column: Column[Any]) -> str | None:
    column_type = column.type
    if isinstance(column_type, DateTime):
        return _typed_field(column, "datetime", provider="date_time_this_year")
    if isinstance(column_type, Date):
        return _typed_field(column, "date", provider="date")
    if isinstance(column_type, JSON):
        return _marker_field(column, "dict", 'json_schema={"value": "word"}')
    if isinstance(column_type, ARRAY):
        return _marker_field(
            column, "list", f"array_length={DEFAULT_ARRAY_LENGTH}"
        )

    return None


def _typed_field(column: Column[Any], py_name: str, *, provider: str) -> str:
    nulls = _null_flags(column)
    if not nulls:
        return f"{column.name}: {py_name}"

    flags = [f'provider="{provider}"', *nulls]
    return f"{column.name}: Annotated[{py_name}, Field({', '.join(flags)})]  # TODO: review"


def _marker_field(column: Column[Any], py_name: str, marker: str) -> str:
    flags = [marker, *_null_flags(column)]
    return f"{column.name}: Annotated[{py_name}, Field({', '.join(flags)})]  # TODO: review"


def _single_pk(column: Column[Any]) -> bool:
    return column.primary_key and len(column.table.primary_key.columns) == 1


def _render_value(
    column: Column[Any], py_name: str, *, comment: str | None = None
) -> str:
    name_provider = _NAME_PROVIDERS.get(column.name)
    if (
        name_provider is None
        and column.name.startswith("is_")
        and _python_type(column) is bool
    ):
        name_provider = "pybool"
    type_provider = _TYPE_PROVIDERS.get(_python_type(column))
    provider = name_provider or type_provider or "word"
    guessed = "review" if name_provider or type_provider else "choose provider"
    if comment is None:
        comment = guessed
    unique = column.unique or _single_pk(column)
    nulls = _null_flags(column)
    if (
        comment == guessed
        and name_provider is None
        and not unique
        and not nulls
        and (type_provider is not None or _python_type(column) is str)
    ):
        return f"{column.name}: {py_name}"

    flags = [f'provider="{provider}"', *nulls]
    if unique:
        flags.insert(1, "unique=True")
    return f"{column.name}: Annotated[{py_name}, Field({', '.join(flags)})]  # TODO: {comment}"


def _null_flags(column: Column[Any]) -> list[str]:
    if column.primary_key or not column.nullable:
        return []

    return ["nullable=True", f"null_probability={NULL_PROBABILITY}"]


def _python_type(column: Column[Any]) -> Any:
    try:
        return column.type.python_type
    except NotImplementedError:
        return str


def _python_name(column: Column[Any]) -> str:
    return _TYPE_NAMES.get(_python_type(column), "str")
