"""Emit Generator source from mapped classes in an importable module."""

from __future__ import annotations

import importlib
import re
import sys
from graphlib import TopologicalSorter
from typing import Any

from .inspector import mapped_classes
from .rules import parent_model, render_column


def emit_module(module_name: str, *, on_missing_parent: str = "error") -> str:
    module = importlib.import_module(module_name)
    warnings: list[str] = []
    models = _ordered(
        _with_parents(
            mapped_classes(module, module_name),
            on_missing_parent=on_missing_parent,
            warnings=warnings,
        ),
        on_missing_parent=on_missing_parent,
        warnings=warnings,
    )
    by_table = _by_table(models)
    lines = [
        "from typing import Annotated",
        "",
        "from synthic import Field, Generator, Ref, SelfRef",
        "",
        *_import_lines(models),
        "",
    ]
    for model in models:
        lines.extend(
            _class_lines(
                model,
                by_table,
                on_missing_parent=on_missing_parent,
                warnings=warnings,
            )
        )
        lines.append("")

    body = "\n".join(lines)
    datetime_import = _datetime_import(body)
    if datetime_import is not None:
        lines.insert(1, datetime_import)
    if re.search(r"\bUUID\b", body):
        position = 2 if datetime_import is not None else 1
        lines.insert(position, "from uuid import UUID")

    for message in warnings:
        print(f"synthic: {message}", file=sys.stderr)

    return "\n".join(lines).rstrip() + "\n"


def _datetime_import(body: str) -> str | None:
    names: list[str] = []
    if re.search(r"\bdate\b", body):
        names.append("date")
    if re.search(r"\bdatetime\b", body):
        names.append("datetime")
    if not names:
        return None

    return f"from datetime import {', '.join(names)}"


def _import_lines(models: list[type[Any]]) -> list[str]:
    grouped: dict[str, list[str]] = {}
    for model in models:
        grouped.setdefault(model.__module__, []).append(model.__name__)

    return [
        f"from {module_name} import {', '.join(names)}"
        for module_name, names in grouped.items()
    ]


def _with_parents(
    models: list[type[Any]],
    *,
    on_missing_parent: str,
    warnings: list[str],
) -> list[type[Any]]:
    selected = list(models)
    seen = set(selected)
    while True:
        known = _registry_tables(selected)
        added = False
        for model in list(selected):
            for column in model.__table__.columns:
                parent = parent_model(
                    column,
                    known,
                    on_missing_parent=on_missing_parent,
                    warnings=warnings,
                )
                if (
                    isinstance(parent, type)
                    and parent is not model
                    and parent not in seen
                ):
                    selected.append(parent)
                    seen.add(parent)
                    added = True
        if not added:
            return selected


def _registry_tables(models: list[type[Any]]) -> dict[Any, type[Any]]:
    found: dict[Any, type[Any]] = {}
    registries: list[Any] = []
    for model in models:
        registry = model.registry
        if registry in registries:
            continue
        registries.append(registry)
        for mapper in registry.mappers:
            found[mapper.local_table] = mapper.class_

    return found


def _by_table(models: list[type[Any]]) -> dict[Any, type[Any]]:
    return {model.__table__: model for model in models}


def _ordered(
    models: list[type[Any]],
    *,
    on_missing_parent: str,
    warnings: list[str],
) -> list[type[Any]]:
    by_table = _by_table(models)
    sorter: TopologicalSorter[type[Any]] = TopologicalSorter()
    for model in sorted(models, key=lambda item: item.__name__):
        parents: list[type[Any]] = []
        for column in model.__table__.columns:
            parent = parent_model(
                column,
                by_table,
                on_missing_parent=on_missing_parent,
                warnings=warnings,
            )
            if (
                isinstance(parent, type)
                and parent is not model
                and parent not in parents
            ):
                parents.append(parent)
        sorter.add(model, *parents)

    return list(sorter.static_order())


def _class_lines(
    model: type[Any],
    by_table: dict[Any, type[Any]],
    *,
    on_missing_parent: str,
    warnings: list[str],
) -> list[str]:
    lines = [
        f"class {model.__name__}Gen(Generator):",
        f"    __model__ = {model.__name__}",
    ]
    for column in model.__table__.columns:
        rendered = render_column(
            column,
            by_table,
            model,
            on_missing_parent=on_missing_parent,
            warnings=warnings,
        )
        if rendered is not None:
            lines.append(f"    {rendered}")

    return lines
