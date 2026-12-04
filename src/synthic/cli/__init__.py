"""Experimental CLI. Generates Generator classes from mapped models."""

from __future__ import annotations

import argparse
import os
import sys
from graphlib import CycleError

from .. import __version__
from ..exceptions import SynthicError
from .emitter import emit_module
from .run import format_result, run_file


def main(argv: list[str] | None = None) -> None:
    sys.path.insert(0, os.getcwd())
    parser = argparse.ArgumentParser(
        prog="synthic",
        description="Experimental synthetic-data CLI. The library API is stable; this command is not.",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    commands = parser.add_subparsers(dest="command", required=True)

    codegen = commands.add_parser(
        "codegen", help="Emit Generator classes from mapped models"
    )
    codegen.add_argument(
        "--models", required=True, help="Importable module of SQLAlchemy models"
    )
    codegen.add_argument(
        "--output", help="Write the module to this file instead of stdout"
    )
    codegen.add_argument(
        "--on-missing-parent",
        choices=("error", "warn"),
        default="error",
        help="No mapped parent for a foreign key: error, or warn and emit a plain field",
    )

    run = commands.add_parser(
        "run", help="Execute Generator classes from a Python file"
    )
    run.add_argument("file", help="Python file of Generator classes")
    run.add_argument("--database-url", required=True)
    run.add_argument("--how-many", type=int, default=10)
    run.add_argument(
        "--strategy", default="orm", choices=("orm", "bulk", "copy")
    )
    run.add_argument("--seed", type=int)
    run.add_argument("--commit", action="store_true")

    try:
        args = parser.parse_args(argv)
        if args.command == "run":
            named = run_file(
                args.file,
                args.database_url,
                how_many=args.how_many,
                strategy=args.strategy,
                seed=args.seed,
                commit=args.commit,
            )
            for name, result in named:
                print(format_result(name, result))

            return

        source = emit_module(
            args.models, on_missing_parent=args.on_missing_parent
        )
        if args.output:
            with open(args.output, "w", encoding="utf-8") as handle:
                handle.write(source)

            return

        sys.stdout.write(source)
    except (SynthicError, CycleError, OSError) as exc:
        print(f"synthic: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
