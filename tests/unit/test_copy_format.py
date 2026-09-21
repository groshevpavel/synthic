"""PostgreSQL text COPY field encoding."""

from synthic import NULL
from synthic.writers.copy import escape_copy_text, format_copy_field, format_copy_row


def test_escape_backslash_tab_newline_cr() -> None:
    assert escape_copy_text("a\\b") == "a\\\\b"
    assert escape_copy_text("a\tb") == "a\\tb"
    assert escape_copy_text("a\nb") == "a\\nb"
    assert escape_copy_text("a\rb") == "a\\rb"


def test_escape_order_backslash_first() -> None:
    assert escape_copy_text("\\\t\n\r") == "\\\\\\t\\n\\r"


def test_format_null_marker() -> None:
    assert format_copy_field(None) == "\\N"
    assert format_copy_field(NULL) == "\\N"


def test_format_literal_backslash_n_is_not_null() -> None:
    assert format_copy_field("\\N") == "\\\\N"


def test_format_row_joins_with_tab() -> None:
    assert format_copy_row(["x", None, "a\tb"]) == "x\t\\N\ta\\tb"


def test_format_json_is_escaped() -> None:
    assert "\\t" in format_copy_field({"k": "a\tb"})
