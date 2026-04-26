"""Regression and property tests for every comparator metric.

These tests don't add coverage of new branches; they pin the
shape (identity, complement, monotonicity, symmetry) of each
metric so a refactor that accidentally collapses a function to
"always 0" or "always 1" fails immediately.
"""

import pytest

from text_to_sql_benchmark.evaluation.metrics import (
    check_component_f1,
    check_exact_match,
    check_execution_match,
    check_row_f1,
    compute_ves,
)


_GOLD = (
    "SELECT a, b FROM t WHERE x = 1 "
    "GROUP BY a ORDER BY b LIMIT 5"
)


class TestIdentity:
    """metric(x, x) == perfect-score."""

    def test_em_identity(self):
        assert check_exact_match(_GOLD, _GOLD) is True

    def test_ex_identity(self):
        rows = [(1,), (2,), (3,)]
        assert check_execution_match(rows, rows) is True

    def test_component_f1_identity(self):
        assert (
            check_component_f1(_GOLD, _GOLD)["overall"]
            == 1.0
        )

    def test_row_f1_identity(self):
        rows = [(1,), (2,), (3,)]
        assert check_row_f1(rows, rows) == 1.0


class TestComplement:
    """metric(x, completely-different) ≈ 0."""

    def test_em_complement(self):
        assert check_exact_match(
            "SELECT 1", "SELECT 2 FROM other"
        ) is False

    def test_row_f1_complement(self):
        assert check_row_f1(
            [(1,)], [(99,)]
        ) == 0.0

    def test_ves_zero_when_ex_fails(self):
        assert compute_ves(False, 1.0, 1.0) == 0.0


class TestMonotonicity:
    """Increasing overlap must not decrease F1."""

    @pytest.mark.parametrize(
        "k", [3, 5, 7, 9],
    )
    def test_row_f1_grows_with_overlap(self, k):
        gold = [(i,) for i in range(10)]
        gen = [(i,) for i in range(k)]
        f1_k = check_row_f1(gen, gold)
        gen_more = [(i,) for i in range(k + 1)]
        f1_kp1 = check_row_f1(gen_more, gold)
        assert f1_kp1 >= f1_k


class TestSymmetry:
    """check_row_f1 is symmetric in its two row args."""

    def test_row_f1_symmetric(self):
        a = [(1,), (2,), (3,)]
        b = [(1,), (4,)]
        assert check_row_f1(a, b) == check_row_f1(b, a)
