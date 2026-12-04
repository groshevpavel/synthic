"""CLI codegen command."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from synthic.cli import main


def test_codegen_command_prints_generators(capsys, monkeypatch) -> None:
    monkeypatch.setattr(
        sys,
        "argv",
        ["synthic", "codegen", "--models", "tests.unit.test_codegen"],
    )
    main()
    out = capsys.readouterr().out
    assert "class OrderGen" in out
    assert "Ref(User.id)" in out


def test_codegen_command_writes_output_file(monkeypatch, tmp_path) -> None:
    target = tmp_path / "gens.py"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "synthic",
            "codegen",
            "--models",
            "tests.unit.test_codegen",
            "--output",
            str(target),
        ],
    )
    main()
    text = target.read_text()
    assert "class UserGen" in text
    assert text.index("class UserGen") < text.index("class OrderGen")


def test_codegen_from_cwd_does_not_need_pythonpath() -> None:
    root = Path(__file__).resolve().parents[2]
    script = Path(sys.executable).with_name("synthic")
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    completed = subprocess.run(
        [str(script), "codegen", "--models", "tests.conftest"],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    assert "Traceback" not in completed.stderr
    assert "class UserGen" in completed.stdout


def test_codegen_warn_flag_prints_missing_parent(capsys) -> None:
    main(
        [
            "codegen",
            "--models",
            "tests.unit.codegen_outside",
            "--on-missing-parent",
            "warn",
        ]
    )
    captured = capsys.readouterr()
    assert "class InvoiceGen" in captured.out
    assert "parent model not imported" in captured.out
    assert "Traceback" not in captured.err
    assert captured.err.startswith("synthic:")
    assert "not imported" in captured.err


def test_cyclic_foreign_keys_exit_without_traceback(capsys) -> None:
    with pytest.raises(SystemExit) as caught:
        main(["codegen", "--models", "tests.unit.codegen_cycle"])
    assert caught.value.code == 1
    err = capsys.readouterr().err
    assert "Traceback" not in err
    assert err.startswith("synthic:")


def test_help_marks_cli_experimental(capsys, monkeypatch) -> None:
    monkeypatch.setattr(sys, "argv", ["synthic", "--help"])
    with pytest.raises(SystemExit) as caught:
        main()
    assert caught.value.code == 0
    assert "experimental" in capsys.readouterr().out.lower()
