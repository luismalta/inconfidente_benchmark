"""Tests for the benchmark DB connection wrapper."""

from unittest.mock import MagicMock

import pytest

from text_to_sql_benchmark.db.connection import (
    BenchmarkDBConnection,
)


def _make_conn(rows, description):
    """Build a connection with mocked cursor."""
    conn = BenchmarkDBConnection.__new__(
        BenchmarkDBConnection
    )
    cursor = MagicMock()
    cursor.fetchall.return_value = rows
    cursor.description = description
    mock_connection = MagicMock()
    mock_connection.cursor.return_value = cursor
    conn.connection = mock_connection
    return conn, cursor


class TestExecuteQueryWithColumns:

    def test_returns_cols_and_rows(self):
        rows = [(1, "a"), (2, "b")]
        description = [("id",), ("name",)]
        conn, _ = _make_conn(rows, description)

        cols, fetched = conn.execute_query_with_columns(
            "SELECT id, name FROM t"
        )

        assert cols == ["id", "name"]
        assert fetched == rows

    def test_empty_description(self):
        conn, _ = _make_conn([], None)

        cols, rows = conn.execute_query_with_columns(
            "DELETE FROM t"
        )

        assert cols == []
        assert rows == []

    def test_no_connection_raises(self):
        conn = BenchmarkDBConnection.__new__(
            BenchmarkDBConnection
        )
        conn.connection = None

        with pytest.raises(ConnectionError):
            conn.execute_query_with_columns(
                "SELECT 1"
            )

    def test_query_failure_rolls_back(self):
        conn, cursor = _make_conn([], [])
        cursor.execute.side_effect = RuntimeError(
            "syntax error"
        )

        with pytest.raises(RuntimeError):
            conn.execute_query_with_columns("BOGUS")

        conn.connection.rollback.assert_called_once()
        cursor.close.assert_called_once()
