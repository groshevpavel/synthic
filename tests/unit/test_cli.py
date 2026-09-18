"""CLI stub."""

import sys

from synthic.cli import main


def test_cli_main_prints_library_hint(capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["synthic"])
    main()
    assert "from synthic import Generator" in capsys.readouterr().out
