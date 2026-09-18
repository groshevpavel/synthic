"""Special marker values."""
from enum import Enum, auto
from typing import Any, Dict, Optional


class _NullType:
    """Marker for NULL database values."""
    _instance: Optional["_NullType"] = None

    def __new__(cls) -> "_NullType":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __repr__(self) -> str:
        return "synthic.NULL"

    def __bool__(self) -> bool:
        return False

    def __copy__(self) -> "_NullType":
        return self

    def __deepcopy__(self, memo: Dict[int, Any]) -> "_NullType":
        return self


NULL = _NullType()


class FieldMode(Enum):
    """Field generation modes."""
    DEFAULT = auto()
    FAKER = auto()
    REFRIGERATOR = auto()
    CALLABLE = auto()
    STATIC = auto()
    NULL = auto()
    SELF_REF = auto()
    JSON_BUILDER = auto()
    GEO = auto()
    ARRAY = auto()
