"""Tests for Test Suite Accuracy execution."""

from text_to_sql_benchmark.evaluation.test_suite import (
    execute_test_suite,
)


_FIXTURE = {
    "name": "tied_top_n",
    "setup_sql": [
        """
        CREATE TABLE t (
            id INTEGER PRIMARY KEY,
            valor INTEGER
        );
        INSERT INTO t (id, valor) VALUES
            (1, 10), (2, 20), (3, 20), (4, 5);
        """,
    ],
}


class TestExecuteTestSuite:

    def test_no_fixtures_returns_none(self):
        match, per_fixture = execute_test_suite(
            "SELECT 1", "SELECT 1", []
        )
        assert match is None
        assert per_fixture == []

    def test_passing_query(self):
        match, per_fixture = execute_test_suite(
            "SELECT id FROM t WHERE valor = 20",
            "SELECT id FROM t WHERE valor = 20",
            [_FIXTURE],
        )
        assert match is True
        assert per_fixture == [True]

    def test_wrong_query_caught_by_fixture(self):
        # Picks one row even though gold returns multiple ties.
        match, per_fixture = execute_test_suite(
            "SELECT id FROM t WHERE valor = 20",
            "SELECT id FROM t WHERE valor = 20 LIMIT 1",
            [_FIXTURE],
        )
        assert match is False
        assert per_fixture == [False]

    def test_generated_empty_returns_false(self):
        match, _ = execute_test_suite(
            "SELECT id FROM t",
            "",
            [_FIXTURE],
        )
        assert match is False

    def test_untranspilable_returns_none(self):
        match, _ = execute_test_suite(
            ") garbage (",
            "SELECT 1",
            [_FIXTURE],
        )
        assert match is None
