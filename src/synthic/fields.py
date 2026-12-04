"""Field metadata, Annotated markers, and deprecated decorators."""

from __future__ import annotations

import warnings
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, replace
from dataclasses import field as dc_field
from typing import Any

from .exceptions import SynthicConfigError
from .markers import NULL, FieldMode


@dataclass(frozen=True)
class FieldMeta:
    """Immutable field metadata."""

    name: str = ""
    python_type: Any = Any
    mode: FieldMode = FieldMode.DEFAULT
    provider: str | None = None
    unique: bool = False
    nullable: bool = False
    depends_on: tuple[str, ...] = dc_field(default_factory=tuple)
    source: type[Any] | None = None
    callable_fn: Callable[..., Any] | None = None
    static_value: Any = NULL
    locale: str | None = None
    null_probability: float = 0.0
    geo_type: str | None = None
    json_schema: dict[str, Any] | None = None
    array_length: int | None = None
    ref_spec: Any = None


@dataclass(frozen=True)
class Field:
    """Declarative faker / geo / json / array marker for Annotated."""

    provider: str | Callable[..., Any] | None = None
    unique: bool = False
    locale: str | None = None
    nullable: bool = False
    null_probability: float = 0.0
    depends_on: tuple[str, ...] | list[str] = ()
    geo_type: str | None = None
    json_schema: dict[str, Any] | None = None
    array_length: int | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.depends_on, tuple):
            object.__setattr__(self, "depends_on", tuple(self.depends_on))


@dataclass(frozen=True)
class Ref:
    """Inline foreign-key source. Shared cursor only when ``name`` is set on this object."""

    column: Any
    mode: str = "memory"
    unique: bool = False
    batch_size: int = 10000
    how_many: int = 100
    query: Callable[..., Any] | None = None
    name: str | None = None


@dataclass(frozen=True)
class SelfRef:
    """Self-reference to previously generated primary keys."""

    null_probability: float = 0.3


class RowView(Mapping[str, Any]):
    """Read-only fields generated so far in the current row."""

    def __init__(self, data: Mapping[str, Any]) -> None:
        self._data = data

    def __getitem__(self, key: str) -> Any:
        return self._data[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._data)

    def __len__(self) -> int:
        return len(self._data)


def derived(
    *, depends_on: list[str] | tuple[str, ...] | None = None
) -> Callable[[Any], Any]:
    """Mark a method as a computed column. Body is ``(self, row: RowView) -> value``."""

    deps = tuple(depends_on or ())

    def decorator(fn: Any) -> Any:
        fn.__synthic_derived__ = deps
        return fn

    return decorator


def _coerce_depends(
    depends_on: list[str] | tuple[str, ...] | None,
) -> tuple[str, ...]:
    return tuple(depends_on or ())


def field(
    provider: str | None = None,
    *,
    unique: bool = False,
    depends_on: list[str] | None = None,
    locale: str | None = None,
    nullable: bool = False,
    null_probability: float = 0.0,
    geo_type: str | None = None,
    json_schema: dict[str, Any] | None = None,
) -> Callable[..., Any]:
    """Deprecated alias of ``Annotated[..., Field(...)]``."""

    def decorator(fn_or_type: Any) -> Any:
        is_callable = callable(fn_or_type) and not isinstance(fn_or_type, type)
        if (
            is_callable
            and provider is None
            and geo_type is None
            and json_schema is None
        ):
            raise SynthicConfigError(
                f"{fn_or_type.__name__}: use @derived for computed fields"
            )

        warnings.warn(
            "field() is deprecated; use Annotated[..., Field(...)]",
            DeprecationWarning,
            stacklevel=2,
        )
        mode = FieldMode.FAKER if provider is not None else FieldMode.DEFAULT
        meta = FieldMeta(
            name=fn_or_type.__name__ if is_callable else "",
            python_type=fn_or_type.__annotations__.get("return", str)
            if is_callable
            else fn_or_type,
            mode=mode,
            provider=provider,
            unique=unique,
            depends_on=_coerce_depends(depends_on),
            callable_fn=None,
            locale=locale,
            nullable=nullable,
            null_probability=null_probability,
            geo_type=geo_type,
            json_schema=json_schema,
        )
        if is_callable:
            fn_or_type.__synthic_field__ = meta
            return fn_or_type

        return meta

    return decorator


def self_reference(null_probability: float = 0.3) -> Callable[[Any], Any]:
    """Deprecated alias of ``Annotated[..., SelfRef(...)]``."""

    def decorator(fn: Any) -> Any:
        warnings.warn(
            "self_reference() is deprecated; use Annotated[..., SelfRef(...)]",
            DeprecationWarning,
            stacklevel=2,
        )
        meta = (
            fn.__synthic_field__
            if hasattr(fn, "__synthic_field__")
            else FieldMeta(name=fn.__name__)
        )
        fn.__synthic_field__ = replace(
            meta,
            mode=FieldMode.SELF_REF,
            null_probability=null_probability,
        )
        return fn

    return decorator
