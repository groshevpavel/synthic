"""Find mapped classes defined in one already imported module."""

from __future__ import annotations

import inspect
from typing import Any


def mapped_classes(module: object, module_name: str) -> list[type[Any]]:
    found: list[type[Any]] = []
    for _, obj in inspect.getmembers(module, inspect.isclass):
        if getattr(obj, "__module__", None) != module_name:
            continue
        if getattr(obj, "__table__", None) is None:
            continue
        found.append(obj)

    return found
