"""Field metadata and decorators."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple, Type, Union

from .markers import FieldMode, NULL


@dataclass(frozen=True)
class FieldMeta:
    """Immutable field metadata."""
    name: str = ""
    python_type: Type[Any] = Any
    mode: FieldMode = FieldMode.DEFAULT
    provider: Optional[str] = None
    unique: bool = False
    nullable: bool = False
    depends_on: Tuple[str, ...] = field(default_factory=tuple)
    source: Optional[Type[Any]] = None
    callable_fn: Optional[Callable[..., Any]] = None
    static_value: Any = NULL
    locale: Optional[str] = None
    null_probability: float = 0.0
    geo_type: Optional[str] = None
    json_schema: Optional[Dict[str, Any]] = None


def field(
    provider: Optional[str] = None,
    *,
    unique: bool = False,
    source: Optional[Type[Any]] = None,
    depends_on: Optional[List[str]] = None,
    locale: Optional[str] = None,
    nullable: bool = False,
    null_probability: float = 0.0,
    geo_type: Optional[str] = None,
    json_schema: Optional[Dict[str, Any]] = None,
) -> Callable[..., Any]:
    """Decorator for generator fields."""
    def decorator(fn_or_type: Any) -> Any:
        is_callable = callable(fn_or_type) and not isinstance(fn_or_type, type)

        meta = FieldMeta(
            name=fn_or_type.__name__ if is_callable else "",
            python_type=fn_or_type.__annotations__.get("return", str) if is_callable else fn_or_type,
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
        if not hasattr(fn, "__synthic_field__"):
            fn.__synthic_field__ = FieldMeta(name=fn.__name__)
        fn.__synthic_field__.mode = FieldMode.SELF_REF
        fn.__synthic_field__.null_probability = null_probability
        return fn
    return decorator
