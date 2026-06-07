"""Regression and property tests for every comparator metric.

These tests don't add coverage of new branches; they pin the
shape (identity, complement) of each metric so a refactor that
accidentally collapses a function to "always 0" or "always 1"
fails immediately.
"""

from text_to_sql_benchmark.evaluation.metrics import (
    check_exact_match,
    check_execution_match,
    compute_ves,
)


_GOLD = "SELECT a, b FROM t WHERE x = 1 GROUP BY a ORDER BY b LIMIT 5"


class TestIdentity:
    """metric(x, x) == perfect-score."""

    def test_em_identity(self):
        assert check_exact_match(_GOLD, _GOLD) is True

    def test_ex_identity(self):
        rows = [(1,), (2,), (3,)]
        assert check_execution_match(rows, rows) is True


class TestComplement:
    """metric(x, completely-different) ≈ 0."""

    def test_em_complement(self):
        assert check_exact_match("SELECT 1", "SELECT 2 FROM other") is False

    def test_ves_zero_when_ex_fails(self):
        assert compute_ves(False, 1.0, 1.0) == 0.0
