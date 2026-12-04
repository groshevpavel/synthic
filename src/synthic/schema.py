"""Build and validate a generator schema when the class is defined."""

from __future__ import annotations

from dataclasses import dataclass, replace
from graphlib import CycleError, TopologicalSorter
from typing import Any, get_args, get_origin, get_type_hints

from faker import Faker

from .exceptions import SynthicConfigError
from .fields import Field, FieldMeta, Ref, SelfRef
from .markers import FieldMode


@dataclass(frozen=True)
class GeneratorSchema:
    fields: dict[str, FieldMeta]
    order: tuple[str, ...]
    pk_name: str | None

    @classmethod
    def empty(cls) -> GeneratorSchema:
        return cls(fields={}, order=(), pk_name=None)


def require_geo_extra() -> None:
    import importlib

    try:
        importlib.import_module("geoalchemy2")
        importlib.import_module("shapely")
    except ImportError as exc:
        raise SynthicConfigError(
            "geo_type requires the postgres extra (geoalchemy2, shapely)"
        ) from exc


def _python_type(hint: Any) -> Any:
    if isinstance(hint, type):
        return hint
    return Any


def _provider_name(name: str, provider: Any) -> str | None:
    if provider is None or isinstance(provider, str):
        return provider
    if callable(provider):
        provider_name = getattr(provider, "__name__", None)
        if isinstance(provider_name, str) and provider_name:
            return provider_name
    raise SynthicConfigError(
        f"Field {name!r} provider must be a faker name or callable"
    )


def _from_field(name: str, hint: Any, marker: Field) -> FieldMeta:
    kinds = [
        marker.provider is not None,
        marker.geo_type is not None,
        marker.json_schema is not None,
        marker.array_length is not None,
    ]
    if sum(kinds) > 1:
        raise SynthicConfigError(
            f"Field {name!r} mixes provider, geo_type, json_schema and array_length"
        )

    mode = FieldMode.DEFAULT
    provider = _provider_name(name, marker.provider)
    if provider is not None:
        mode = FieldMode.FAKER
    elif marker.geo_type is not None:
        mode = FieldMode.GEO
    elif marker.json_schema is not None:
        mode = FieldMode.JSON_BUILDER
    elif marker.array_length is not None:
        mode = FieldMode.ARRAY

    return FieldMeta(
        name=name,
        python_type=_python_type(hint),
        mode=mode,
        provider=provider,
        unique=marker.unique,
        nullable=marker.nullable,
        depends_on=tuple(marker.depends_on),
        locale=marker.locale,
        null_probability=marker.null_probability,
        geo_type=marker.geo_type,
        json_schema=marker.json_schema,
        array_length=marker.array_length,
    )


def _from_ref(name: str, hint: Any, marker: Ref) -> FieldMeta:
    return FieldMeta(
        name=name,
        python_type=_python_type(hint),
        mode=FieldMode.REFRIGERATOR,
        ref_spec=marker,
        unique=marker.unique,
    )


def _from_self(name: str, hint: Any, marker: SelfRef) -> FieldMeta:
    return FieldMeta(
        name=name,
        python_type=_python_type(hint),
        mode=FieldMode.SELF_REF,
        null_probability=marker.null_probability,
    )


def _annotation_fields(cls: type[Any]) -> dict[str, FieldMeta]:
    from typing import Annotated, ClassVar

    try:
        hints = get_type_hints(cls, include_extras=True)
    except Exception as exc:
        raise SynthicConfigError(
            f"Cannot resolve annotations on {cls.__name__}: {exc}"
        ) from exc

    fields: dict[str, FieldMeta] = {}
    for name, hint in hints.items():
        if name.startswith("_") or name == "__model__":
            continue
        if get_origin(hint) is ClassVar:
            continue

        if get_origin(hint) is Annotated:
            args = get_args(hint)
            base = args[0]
            marker = next(
                (
                    item
                    for item in args[1:]
                    if isinstance(item, (Field, Ref, SelfRef))
                ),
                None,
            )  # fmt: skip
            if isinstance(marker, Field):
                fields[name] = _from_field(name, base, marker)
            elif isinstance(marker, Ref):
                fields[name] = _from_ref(name, base, marker)
            elif isinstance(marker, SelfRef):
                fields[name] = _from_self(name, base, marker)
            else:
                fields[name] = FieldMeta(
                    name=name, python_type=_python_type(base)
                )
        else:
            fields[name] = FieldMeta(name=name, python_type=_python_type(hint))

    return fields


def _method_fields(cls: type[Any]) -> dict[str, FieldMeta]:
    from .generator import Generator

    found: dict[str, FieldMeta] = {}
    for klass in reversed(cls.__mro__):
        if klass is Generator or klass is object:
            continue
        for name, attr in klass.__dict__.items():
            if name.startswith("_") or not callable(attr):
                continue

            deps = getattr(attr, "__synthic_derived__", None)
            if deps is not None:
                try:
                    return_type = get_type_hints(attr).get("return", Any)
                except Exception:
                    return_type = Any
                found[name] = FieldMeta(
                    name=name,
                    python_type=_python_type(return_type),
                    mode=FieldMode.CALLABLE,
                    depends_on=tuple(deps),
                    callable_fn=attr,
                )
                continue

            legacy = getattr(attr, "__synthic_field__", None)
            if legacy is not None:
                found[name] = replace(legacy, name=name)

    return found


def _pk_name(columns: dict[str, Any]) -> str | None:
    names = [
        name
        for name, column in columns.items()
        if getattr(column, "primary_key", False)
    ]  # fmt: skip
    if len(names) == 1:
        return names[0]

    return None


def _faker_probe(field_name: str, locale: str | None) -> Faker:
    try:
        return Faker(locale) if locale else Faker()
    except AttributeError as exc:
        raise SynthicConfigError(
            f"Field {field_name!r} has invalid locale {locale!r}"
        ) from exc


def _check_json_providers(
    field_name: str, spec: dict[str, Any], probe: Faker
) -> None:
    for provider in spec.values():
        if isinstance(provider, dict):
            _check_json_providers(field_name, provider, probe)
            continue

        provider_name = str(provider)
        if not hasattr(probe, provider_name):
            raise SynthicConfigError(
                f"Unknown Faker provider {provider_name!r} in json_schema of field {field_name!r}"
            )


def build_schema(cls: type[Any]) -> GeneratorSchema:
    fields = _annotation_fields(cls)
    fields.update(_method_fields(cls))
    model = getattr(cls, "__model__", None)
    if not fields:
        columns = {}
        if model is not None and hasattr(model, "__table__"):
            columns = {
                col.name: col
                for col in model.__table__.columns
            }  # fmt: skip
        return GeneratorSchema(fields={}, order=(), pk_name=_pk_name(columns))

    if model is None or not hasattr(model, "__table__"):
        raise SynthicConfigError(
            f"{cls.__name__}: __model__ is required when fields are declared"
        )

    columns = {
        col.name: col
        for col in model.__table__.columns
    }  # fmt: skip
    for name in fields:
        if name not in columns:
            raise SynthicConfigError(
                f"Field {name!r} is not a column of {model.__name__}"
            )

    for name, meta in fields.items():
        for dep in meta.depends_on:
            if dep not in fields:
                raise SynthicConfigError(
                    f"Field {name!r} depends on unknown field {dep!r}"
                )
        if meta.provider is not None or meta.json_schema is not None:
            probe = _faker_probe(name, meta.locale)
            if meta.provider is not None and not hasattr(probe, meta.provider):
                raise SynthicConfigError(
                    f"Unknown Faker provider {meta.provider!r} for field {name!r}"
                )
            if meta.json_schema is not None:
                _check_json_providers(name, meta.json_schema, probe)
        if meta.geo_type is not None:
            if meta.geo_type not in {"point", "polygon"}:
                raise SynthicConfigError(
                    f"Field {name!r} has unsupported geo_type {meta.geo_type!r}"
                )
            require_geo_extra()
        if meta.array_length is not None:
            column = columns[name]
            type_name = type(column.type).__name__
            if type_name != "ARRAY":
                raise SynthicConfigError(
                    f"Field {name!r} array_length requires a PostgreSQL ARRAY column"
                )
        if meta.mode == FieldMode.SELF_REF:
            pk = _pk_name(columns)
            if pk is None:
                raise SynthicConfigError(
                    f"Field {name!r} self-reference requires a single primary key"
                )

    graph = {
        name: set(meta.depends_on)
        for name, meta in fields.items()
    }  # fmt: skip
    try:
        order = tuple(TopologicalSorter(graph).static_order())
    except CycleError as exc:
        raise SynthicConfigError(f"Circular dependency: {exc}") from exc

    return GeneratorSchema(
        fields=fields, order=order, pk_name=_pk_name(columns)
    )
