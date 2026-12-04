"""Execute generated Generator classes in foreign-key order."""

from __future__ import annotations

import importlib.util
from graphlib import TopologicalSorter

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from ..generator import Generator
from ..writers.base import GenerationResult


def run_generators(
    classes: list[type[Generator]],
    session: Session,
    *,
    how_many: int,
    strategy: str,
    seed: int | None,
    commit: bool,
) -> list[GenerationResult]:
    results: list[GenerationResult] = []
    for index, cls in enumerate(order_generators(classes)):
        run_seed = None if seed is None else seed + index
        generator = cls(how_many=how_many, seed=run_seed)
        results.append(
            generator.save(
                session, count=how_many, strategy=strategy, commit=commit
            )
        )

    return results


def order_generators(classes: list[type[Generator]]) -> list[type[Generator]]:
    by_table: dict[str, type[Generator]] = {}
    for cls in classes:
        model = cls.__model__
        tablename = getattr(model, "__tablename__", None)
        if isinstance(tablename, str):
            by_table[tablename] = cls

    sorter: TopologicalSorter[type[Generator]] = TopologicalSorter()
    for cls in sorted(classes, key=lambda item: item.__name__):
        parents: list[type[Generator]] = []
        for meta in cls.__synthic_schema__.fields.values():
            ref = meta.ref_spec
            if ref is None:
                continue
            parent = by_table.get(ref.column.table.name)
            if (
                parent is not None
                and parent is not cls
                and parent not in parents
            ):
                parents.append(parent)
        sorter.add(cls, *parents)

    return list(sorter.static_order())


def load_generators(path: str) -> list[type[Generator]]:
    spec = importlib.util.spec_from_file_location("synthic_run_target", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load generator file {path}")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    found: list[type[Generator]] = []
    for value in vars(module).values():
        if (
            isinstance(value, type)
            and issubclass(value, Generator)
            and value is not Generator
        ):
            if getattr(value, "__module__", None) == module.__name__:
                found.append(value)

    return found


def run_file(
    path: str,
    database_url: str,
    *,
    how_many: int,
    strategy: str,
    seed: int | None,
    commit: bool,
) -> list[tuple[str, GenerationResult]]:
    classes = load_generators(path)
    engine = create_engine(database_url)
    session = Session(engine)
    try:
        ordered = order_generators(classes)
        results = run_generators(
            ordered,
            session,
            how_many=how_many,
            strategy=strategy,
            seed=seed,
            commit=commit,
        )
        named = list(
            zip(
                (
                    cls.__name__
                    for cls in ordered
                ),
                results,
                strict=True,
            )
        )  # fmt: skip
        if not commit:
            session.rollback()

        return named
    finally:
        session.close()
        engine.dispose()


def format_result(name: str, result: GenerationResult) -> str:
    return f"{name} rows={result.rows} batches={result.batches} strategy={result.strategy} elapsed={result.elapsed:.3f}"
