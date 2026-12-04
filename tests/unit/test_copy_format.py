"""PostgreSQL text COPY field encoding."""

from sqlalchemy import ARRAY, Column, Integer, MetaData, String, Table

from synthic import NULL
from synthic.writers.copy import (
    copy_relation,
    escape_copy_text,
    format_copy_field,
    format_copy_row,
)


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


def test_format_array_is_postgres_literal() -> None:
    column = Column("tags", ARRAY(String))
    assert (
        format_copy_field(["FOqE", "AHzI", "IvCWen"], column)
        == '{"FOqE","AHzI","IvCWen"}'
    )
    assert format_copy_field(["a,b", None], column) == '{"a,b",NULL}'


def test_sync_copy_qualifies_schema() -> None:
    from types import SimpleNamespace
    from unittest.mock import Mock

    from synthic.writers.copy import CopyWriter

    table = Table("accounts", MetaData(), Column("id", Integer), schema="dm")
    session = Mock()
    cursor = Mock()
    driver = Mock()
    driver.cursor.return_value = cursor
    proxied = Mock()
    proxied.driver_connection = driver
    connection = Mock()
    connection.connection = proxied
    session.connection.return_value = connection
    CopyWriter().write(
        session,
        [SimpleNamespace(id=1)],
        table,
        batch_size=10,
        commit=False,
        checkpoint_every=None,
        columns=["id"],
    )
    statement = cursor.copy_expert.call_args.args[0]
    assert '"dm"."accounts"' in statement
    cursor.copy_from.assert_not_called()


def test_copy_relation_includes_schema() -> None:
    table = Table("accounts", MetaData(), Column("id", Integer), schema="dm")
    assert copy_relation(table) == '"dm"."accounts"'
    bare = Table("accounts", MetaData(), Column("id", Integer))
    assert copy_relation(bare) == '"accounts"'
