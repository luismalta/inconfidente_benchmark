"""Tests for evaluation metrics."""

from decimal import Decimal

from text_to_sql_benchmark.evaluation.metrics import (
    normalize_sql,
    normalize_result,
    check_exact_match,
    check_execution_match,
)


class TestNormalizeSQL:

    def test_lowercase(self):
        assert (
            normalize_sql("SELECT * FROM Table")
            == "select * from table"
        )

    def test_remove_semicolon(self):
        result = normalize_sql("SELECT * FROM t;")
        assert not result.endswith(";")

    def test_remove_schema_prefix(self):
        result = normalize_sql(
            "SELECT * FROM public.table"
        )
        assert "public." not in result

    def test_remove_alias(self):
        result = normalize_sql(
            "SELECT COUNT(*) AS total FROM t"
        )
        assert " as " not in result

    def test_cast_type_preserved(self):
        """CAST(col AS type) must not have its type removed.

        sqlglot normalises INTEGER → INT, so we check for
        the canonical short form.
        """
        result = normalize_sql(
            "SELECT CAST(price AS INTEGER) FROM t"
        )
        # sqlglot normalises INTEGER to INT; the type must
        # still be present (not dropped as a column alias)
        assert "int" in result
        assert "cast" in result

    def test_normalize_whitespace(self):
        sql = "SELECT  *   FROM    t   WHERE   id = 1"
        result = normalize_sql(sql)
        assert "  " not in result

    def test_remove_comments(self):
        sql = "SELECT * FROM t -- comment"
        result = normalize_sql(sql)
        assert "comment" not in result

    def test_empty(self):
        assert normalize_sql("") == ""
        assert normalize_sql(None) == ""


class TestExactMatch:

    def test_identical(self):
        sql = "SELECT COUNT(*) FROM detalhes_despesa"
        assert check_exact_match(sql, sql) is True

    def test_case_insensitive(self):
        assert check_exact_match(
            "select count(*) from t",
            "SELECT COUNT(*) FROM t",
        ) is True

    def test_alias_difference(self):
        assert check_exact_match(
            "SELECT COUNT(*) FROM t",
            "SELECT COUNT(*) as total FROM t",
        ) is True

    def test_different_queries(self):
        assert check_exact_match(
            "SELECT COUNT(*) FROM t",
            "SELECT SUM(valor) FROM t",
        ) is False

    def test_none_input(self):
        assert check_exact_match(None, "S") is False
        assert check_exact_match("S", None) is False

    def test_schema_prefix_ignored(self):
        assert check_exact_match(
            "SELECT * FROM public.t",
            "SELECT * FROM t",
        ) is True

    def test_semicolon_ignored(self):
        assert check_exact_match(
            "SELECT * FROM t;",
            "SELECT * FROM t",
        ) is True

    def test_select_column_reorder(self):
        """Column order in SELECT must not affect EM."""
        assert check_exact_match(
            "SELECT a, b FROM t",
            "SELECT b, a FROM t",
        ) is True

    def test_where_condition_reorder(self):
        """AND condition order in WHERE must not affect EM."""
        assert check_exact_match(
            "SELECT x FROM t WHERE x = 1 AND y = 2",
            "SELECT x FROM t WHERE y = 2 AND x = 1",
        ) is True


class TestExecutionMatch:

    def test_identical_strings(self):
        r = "[(62171,)]"
        assert check_execution_match(r, r) is True

    def test_different_order(self):
        assert check_execution_match(
            "[(2, 'b'), (1, 'a')]",
            "[(1, 'a'), (2, 'b')]",
        ) is True

    def test_different_values(self):
        assert check_execution_match(
            "[(1,)]", "[(2,)]"
        ) is False

    def test_none_generated(self):
        assert check_execution_match(
            None, "[(1,)]"
        ) is False

    def test_none_expected(self):
        assert check_execution_match(
            "[(1,)]", None
        ) is False

    def test_list_input(self):
        assert check_execution_match(
            [(1,)], [(1,)]
        ) is True

    def test_list_different_order(self):
        assert check_execution_match(
            [(2,), (1,)], [(1,), (2,)]
        ) is True

    def test_order_by_sensitive_different(self):
        """With ORDER BY, different row order → EX=False."""
        assert check_execution_match(
            [(3,), (2,), (1,)],
            [(1,), (2,), (3,)],
            gold_sql=(
                "SELECT val FROM t ORDER BY val ASC"
            ),
        ) is False

    def test_order_by_sensitive_same(self):
        """With ORDER BY, same row order → EX=True."""
        assert check_execution_match(
            [(1,), (2,), (3,)],
            [(1,), (2,), (3,)],
            gold_sql=(
                "SELECT val FROM t ORDER BY val ASC"
            ),
        ) is True

    def test_no_order_by_insensitive(self):
        """Without ORDER BY, different row order → EX=True."""
        assert check_execution_match(
            [(3,), (2,), (1,)],
            [(1,), (2,), (3,)],
        ) is True


class TestNormalizeResult:

    def test_none(self):
        assert normalize_result(None) == ""

    def test_decimal_conversion(self):
        result = normalize_result(
            [(Decimal("10.50"),)]
        )
        assert "10.5" in result

    def test_string_list(self):
        result = normalize_result("[(1,), (2,)]")
        assert result == str(sorted([(1,), (2,)]))

    def test_list_sorted(self):
        result = normalize_result(
            [(3, "c"), (1, "a"), (2, "b")]
        )
        expected = str(
            sorted([(3, "c"), (1, "a"), (2, "b")])
        )
        assert result == expected
