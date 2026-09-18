"""Field metadata and decorators."""

from __future__ import annotations

from dataclasses import dataclass, replace
from dataclasses import field as dc_field
from typing import Any, Callable

from .markers import NULL, FieldMode


@dataclass(frozen=True)
class FieldMeta:
    """Immutable field metadata."""

    name: str = ""
    python_type: type[Any] = Any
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


def field(
    provider: str | None = None,
    *,
    unique: bool = False,
    source: type[Any] | None = None,
    depends_on: list[str] | None = None,
    locale: str | None = None,
    nullable: bool = False,
    null_probability: float = 0.0,
    geo_type: str | None = None,
    json_schema: dict[str, Any] | None = None,
) -> Callable[..., Any]:
    """Decorator for generator fields."""

    def decorator(fn_or_type: Any) -> Any:
        is_callable = callable(fn_or_type) and not isinstance(fn_or_type, type)

        meta = FieldMeta(
            name=fn_or_type.__name__ if is_callable else "",
            python_type=fn_or_type.__annotations__.get("return", str) if is_callable else fn_or_type,
            mode=FieldMode.FAKER if provider is not None else FieldMode.DEFAULT,
            provider=provider,
            unique=unique,
            source=source,
            depends_on=tuple(depends_on) if depends_on else (),
            callable_fn=fn_or_type if is_callable else None,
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
    """Decorator for self-referencing fields."""

    def decorator(fn: Any) -> Any:
        meta = fn.__synthic_field__ if hasattr(fn, "__synthic_field__") else FieldMeta(name=fn.__name__)
        fn.__synthic_field__ = replace(
            meta,
            mode=FieldMode.SELF_REF,
            null_probability=null_probability,
        )
        return fn

    return decorator
