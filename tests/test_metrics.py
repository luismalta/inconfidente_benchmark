"""Tests for evaluation metrics."""

import unicodedata
from decimal import Decimal

from text_to_sql_benchmark.evaluation.metrics import (
    check_component_f1,
    check_exact_match,
    check_execution_match,
    check_row_f1,
    compute_ves,
    get_parse_failure_stats,
    normalize_result,
    normalize_sql,
    reset_parse_failure_stats,
)


class TestNormalizeSQL:
    def test_lowercase(self):
        assert normalize_sql("SELECT * FROM Table") == "select * from table"

    def test_remove_semicolon(self):
        result = normalize_sql("SELECT * FROM t;")
        assert not result.endswith(";")

    def test_remove_schema_prefix(self):
        result = normalize_sql("SELECT * FROM public.table")
        assert "public." not in result

    def test_remove_alias(self):
        result = normalize_sql("SELECT COUNT(*) AS total FROM t")
        assert " as " not in result

    def test_cast_type_preserved(self):
        """CAST(col AS type) must not have its type removed.

        sqlglot normalises INTEGER → INT, so we check for
        the canonical short form.
        """
        result = normalize_sql("SELECT CAST(price AS INTEGER) FROM t")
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
        assert (
            check_exact_match(
                "select count(*) from t",
                "SELECT COUNT(*) FROM t",
            )
            is True
        )

    def test_alias_difference(self):
        assert (
            check_exact_match(
                "SELECT COUNT(*) FROM t",
                "SELECT COUNT(*) as total FROM t",
            )
            is True
        )

    def test_different_queries(self):
        assert (
            check_exact_match(
                "SELECT COUNT(*) FROM t",
                "SELECT SUM(valor) FROM t",
            )
            is False
        )

    def test_none_input(self):
        assert check_exact_match(None, "S") is False
        assert check_exact_match("S", None) is False

    def test_schema_prefix_ignored(self):
        assert (
            check_exact_match(
                "SELECT * FROM public.t",
                "SELECT * FROM t",
            )
            is True
        )

    def test_semicolon_ignored(self):
        assert (
            check_exact_match(
                "SELECT * FROM t;",
                "SELECT * FROM t",
            )
            is True
        )

    def test_select_column_reorder(self):
        """Column order in SELECT must not affect EM."""
        assert (
            check_exact_match(
                "SELECT a, b FROM t",
                "SELECT b, a FROM t",
            )
            is True
        )

    def test_where_condition_reorder(self):
        """AND condition order in WHERE must not affect EM."""
        assert (
            check_exact_match(
                "SELECT x FROM t WHERE x = 1 AND y = 2",
                "SELECT x FROM t WHERE y = 2 AND x = 1",
            )
            is True
        )


class TestExecutionMatch:
    def test_identical_strings(self):
        r = "[(62171,)]"
        assert check_execution_match(r, r) is True

    def test_different_order(self):
        assert (
            check_execution_match(
                "[(2, 'b'), (1, 'a')]",
                "[(1, 'a'), (2, 'b')]",
            )
            is True
        )

    def test_different_values(self):
        assert check_execution_match("[(1,)]", "[(2,)]") is False

    def test_none_generated(self):
        assert check_execution_match(None, "[(1,)]") is False

    def test_none_expected(self):
        assert check_execution_match("[(1,)]", None) is False

    def test_list_input(self):
        assert check_execution_match([(1,)], [(1,)]) is True

    def test_list_different_order(self):
        assert check_execution_match([(2,), (1,)], [(1,), (2,)]) is True

    def test_order_by_sensitive_different(self):
        """With ORDER BY, different row order → EX=False."""
        assert (
            check_execution_match(
                [(3,), (2,), (1,)],
                [(1,), (2,), (3,)],
                gold_sql=("SELECT val FROM t ORDER BY val ASC"),
            )
            is False
        )

    def test_order_by_sensitive_same(self):
        """With ORDER BY, same row order → EX=True."""
        assert (
            check_execution_match(
                [(1,), (2,), (3,)],
                [(1,), (2,), (3,)],
                gold_sql=("SELECT val FROM t ORDER BY val ASC"),
            )
            is True
        )

    def test_no_order_by_insensitive(self):
        """Without ORDER BY, different row order → EX=True."""
        assert (
            check_execution_match(
                [(3,), (2,), (1,)],
                [(1,), (2,), (3,)],
            )
            is True
        )


class TestNormalizeResult:
    def test_none(self):
        assert normalize_result(None) == ""

    def test_decimal_conversion(self):
        result = normalize_result([(Decimal("10.50"),)])
        assert "10.5" in result

    def test_string_list(self):
        """ints are canonicalised to floats; the test asserts on
        the canonical form."""
        result = normalize_result("[(1,), (2,)]")
        assert result == "[(1.0,), (2.0,)]"

    def test_list_sorted(self):
        result = normalize_result([(3, "c"), (1, "a"), (2, "b")])
        assert result == ("[(1.0, 'a'), (2.0, 'b'), (3.0, 'c')]")

    def test_int_float_collapse(self):
        """int and float of the same value normalise equal (T3)."""
        assert normalize_result([(100,)]) == normalize_result([(100.0,)])
        assert normalize_result([(100,)]) == normalize_result(
            [(Decimal("100"),)]
        )

    def test_string_strip_and_nfc(self):
        """Trailing whitespace + NFD Unicode collapse to NFC (T4)."""
        nfd = unicodedata.normalize("NFD", "São João")
        assert normalize_result([(nfd,)]) == normalize_result([("São João",)])
        assert normalize_result([("Barroso ",)]) == normalize_result(
            [("Barroso",)]
        )

    def test_float_precision_collapse(self):
        """0.1 + 0.2 collapses to 0.3 within 6 decimals (T3)."""
        assert normalize_result([(0.1 + 0.2,)]) == normalize_result([(0.3,)])


class TestExecutionMatchAnswerSpec:
    """answer_spec contract checks (T8, T9)."""

    def test_required_columns_subset_passes(self):
        """Generated has extra column; required matches → True."""
        gen = (
            ["valor", "extra"],
            [(100.0, "x"), (200.0, "y")],
        )
        gold = (
            ["valor"],
            [(100.0,), (200.0,)],
        )
        assert (
            check_execution_match(
                gen,
                gold,
                answer_spec={"required_columns": ["valor"]},
            )
            is True
        )

    def test_required_columns_missing_fails(self):
        gen = (["other"], [(1,)])
        gold = (["valor"], [(1,)])
        assert (
            check_execution_match(
                gen,
                gold,
                answer_spec={"required_columns": ["valor"]},
            )
            is False
        )

    def test_numeric_tolerance_accepts_small_drift(self):
        gen = [(100.001,)]
        gold = [(100.0,)]
        assert (
            check_execution_match(
                gen,
                gold,
                answer_spec={"numeric_tolerance": 0.01},
            )
            is True
        )

    def test_numeric_tolerance_rejects_large_drift(self):
        gen = [(110.0,)]
        gold = [(100.0,)]
        assert (
            check_execution_match(
                gen,
                gold,
                answer_spec={"numeric_tolerance": 0.01},
            )
            is False
        )

    def test_aggregate_gold_gets_default_tolerance(self):
        """SUM/AVG in gold_sql triggers automatic 1e-3 tolerance
        when answer_spec does not pin numeric_tolerance."""
        gen = [(1234.5675,)]
        gold = [(1234.5670,)]
        assert (
            check_execution_match(
                gen,
                gold,
                gold_sql="SELECT SUM(valor) FROM t",
            )
            is True
        )

    def test_aggregate_default_still_rejects_large_drift(self):
        gen = [(1240.0,)]
        gold = [(1000.0,)]
        assert (
            check_execution_match(
                gen,
                gold,
                gold_sql="SELECT AVG(valor) FROM t",
            )
            is False
        )

    def test_non_aggregate_gold_keeps_exact_comparison(self):
        """Without aggregate functions, default tolerance stays 0."""
        gen = [(100.001,)]
        gold = [(100.0,)]
        assert (
            check_execution_match(
                gen,
                gold,
                gold_sql="SELECT valor FROM t",
            )
            is False
        )

    def test_explicit_zero_tolerance_overrides_aggregate_default(self):
        """answer_spec.numeric_tolerance=0.0 forces exact match
        even when gold has SUM."""
        gen = [(1234.5675,)]
        gold = [(1234.5670,)]
        assert (
            check_execution_match(
                gen,
                gold,
                gold_sql="SELECT SUM(valor) FROM t",
                answer_spec={"numeric_tolerance": 0.0},
            )
            is False
        )

    def test_explicit_row_order_ordered(self):
        """row_order='ordered' forces order even without ORDER BY."""
        assert (
            check_execution_match(
                [(1,), (2,)],
                [(2,), (1,)],
                answer_spec={"row_order": "ordered"},
            )
            is False
        )

    def test_explicit_row_order_irrelevant(self):
        """row_order='irrelevant' overrides gold ORDER BY."""
        assert (
            check_execution_match(
                [(2,), (1,)],
                [(1,), (2,)],
                gold_sql="SELECT v FROM t ORDER BY v",
                answer_spec={"row_order": "irrelevant"},
            )
            is True
        )


class TestComponentF1:
    def test_identical_queries(self):
        sql = "SELECT a, b FROM t WHERE c = 1 GROUP BY a ORDER BY a LIMIT 10"
        f1 = check_component_f1(sql, sql)
        assert f1["overall"] == 1.0
        assert f1["select"] == 1.0
        assert f1["where"] == 1.0
        assert f1["group_by"] == 1.0
        assert f1["order_by"] == 1.0

    def test_where_differs(self):
        f1 = check_component_f1(
            "SELECT a FROM t WHERE x = 1",
            "SELECT a FROM t WHERE y = 2",
        )
        assert f1["select"] == 1.0
        assert f1["from"] == 1.0
        assert f1["where"] == 0.0
        assert f1["overall"] < 1.0
        assert f1["overall"] > 0.0

    def test_unparseable_returns_zero(self):
        f1 = check_component_f1(
            "GIBBERISH NOT SQL",
            "SELECT 1",
        )
        assert f1["overall"] == 0.0


class TestRowF1:
    def test_identical_rows(self):
        rows = [(1, "a"), (2, "b"), (3, "c")]
        assert check_row_f1(rows, rows) == 1.0

    def test_partial_overlap_top_n(self):
        gen = [(i,) for i in range(7)]
        gold = [(i,) for i in range(10)]
        f1 = check_row_f1(gen, gold)
        # P=7/7=1.0, R=7/10=0.7, F1=2*0.7/1.7
        assert abs(f1 - 0.8235294117647) < 1e-6

    def test_no_overlap(self):
        assert check_row_f1([(99,)], [(1,)]) == 0.0

    def test_symmetry(self):
        a = [(1,), (2,), (3,)]
        b = [(1,), (2,), (4,)]
        assert check_row_f1(a, b) == check_row_f1(b, a)

    def test_order_insensitive(self):
        assert (
            check_row_f1(
                [(3,), (1,), (2,)],
                [(1,), (2,), (3,)],
            )
            == 1.0
        )

    def test_required_columns_projection(self):
        gen = (
            ["valor", "extra"],
            [(1.0, "junk"), (2.0, "junk")],
        )
        gold = (["valor"], [(1.0,), (2.0,)])
        assert (
            check_row_f1(
                gen,
                gold,
                answer_spec={"required_columns": ["valor"]},
            )
            == 1.0
        )


class TestExactMatchAliases:
    """T2: alias normalisation in component extraction."""

    def test_select_alias_difference(self):
        assert (
            check_exact_match(
                "SELECT SUM(valor) AS total FROM t",
                "SELECT SUM(valor) AS valor_total FROM t",
            )
            is True
        )

    def test_table_qualifier_dropped_single_table(self):
        """When there's a single table, ``d.col`` and ``col``
        should be treated as equal."""
        assert (
            check_exact_match(
                "SELECT d.valor FROM detalhes_despesa d "
                "WHERE d.municipio = 'X'",
                "SELECT valor FROM detalhes_despesa WHERE municipio = 'X'",
            )
            is True
        )


class TestVES:
    def test_zero_when_ex_fails(self):
        assert compute_ves(False, 1.0, 0.5) == 0.0

    def test_one_when_times_equal(self):
        assert compute_ves(True, 1.0, 1.0) == 1.0

    def test_two_when_gen_is_4x_faster(self):
        # sqrt(4.0/1.0) = 2.0
        assert compute_ves(True, 4.0, 1.0) == 2.0

    def test_clamped_at_cap(self):
        # gen 100x faster: sqrt(100) = 10, cap at 4.
        assert compute_ves(True, 100.0, 1.0) == 4.0

    def test_zero_gen_treated_as_eps(self):
        # gen_time=0 should not divide by zero.
        v = compute_ves(True, 1.0, 0.0)
        assert v == 4.0


class TestParseFailureCounter:
    def test_failure_counted(self):
        reset_parse_failure_stats()
        # Force normalize_sql to fail by giving it a string
        # sqlglot can't parse.
        normalize_sql(") not sql (")
        stats = get_parse_failure_stats()
        assert stats["normalize_sql"] >= 1

    def test_reset_clears_counts(self):
        normalize_sql(") not sql (")
        reset_parse_failure_stats()
        stats = get_parse_failure_stats()
        assert all(v == 0 for v in stats.values())


class TestExecutionMatchProjection:
    """EX should match the gold's output columns by name and ignore
    any extra columns the generated query returns (e.g. SELECT *),
    without per-case required_columns annotation."""

    def test_extra_generated_column_ignored(self):
        gold = (["municipio", "valor"], [("X", 100.0), ("Y", 200.0)])
        gen = (
            ["municipio", "valor", "funcao"],
            [("X", 100.0, "saude"), ("Y", 200.0, "educacao")],
        )
        assert check_execution_match(gen, gold) is True

    def test_select_star_extra_and_reordered_columns(self):
        gold = (["municipio", "valor"], [("X", 100.0)])
        gen = (["valor", "funcao", "municipio"], [(100.0, "saude", "X")])
        assert check_execution_match(gen, gold) is True

    def test_extra_column_with_wrong_gold_value_fails(self):
        gold = (["municipio", "valor"], [("X", 100.0)])
        gen = (["municipio", "valor", "f"], [("X", 999.0, "z")])
        assert check_execution_match(gen, gold) is False

    def test_missing_gold_column_fails(self):
        gold = (["municipio", "valor"], [("X", 100.0)])
        gen = (["municipio"], [("X",)])
        assert check_execution_match(gen, gold) is False

    def test_projection_preserves_row_correlation(self):
        # Same columns, equal arity, values swapped across rows: the
        # rows differ, so this must NOT match (no per-column matching).
        gold = (["a", "b"], [(1, "x"), (2, "y")])
        gen = (["a", "b"], [(1, "y"), (2, "x")])
        assert check_execution_match(gen, gold) is False


class TestExecutionMatchOrderingTies:
    """EX should accept correct rankings whose only difference from the
    gold is the order of rows tied on the gold's ORDER BY key (gold
    often adds non-deterministic tie-breaker columns not in the output)."""

    _SQL = "SELECT nome, valor FROM t ORDER BY valor DESC"

    def test_tie_reorder_passes(self):
        gold = (["nome", "valor"], [("a", 10.0), ("b", 10.0), ("c", 5.0)])
        gen = (["nome", "valor"], [("b", 10.0), ("a", 10.0), ("c", 5.0)])
        assert check_execution_match(gen, gold, gold_sql=self._SQL) is True

    def test_exact_order_still_passes(self):
        gold = (["nome", "valor"], [("a", 10.0), ("c", 5.0)])
        gen = (["nome", "valor"], [("a", 10.0), ("c", 5.0)])
        assert check_execution_match(gen, gold, gold_sql=self._SQL) is True

    def test_wrong_primary_order_fails(self):
        gold = (["nome", "valor"], [("a", 10.0), ("b", 5.0)])
        gen = (["nome", "valor"], [("b", 5.0), ("a", 10.0)])
        assert check_execution_match(gen, gold, gold_sql=self._SQL) is False

    def test_missing_row_fails_even_with_tie_relaxation(self):
        gold = (["nome", "valor"], [("a", 10.0), ("b", 10.0), ("c", 5.0)])
        gen = (["nome", "valor"], [("b", 10.0), ("c", 5.0)])
        assert check_execution_match(gen, gold, gold_sql=self._SQL) is False

    def test_tie_reorder_with_extra_column(self):
        gold = (["nome", "valor"], [("a", 10.0), ("b", 10.0)])
        gen = (
            ["nome", "valor", "x"],
            [("b", 10.0, 1), ("a", 10.0, 2)],
        )
        assert check_execution_match(gen, gold, gold_sql=self._SQL) is True

    def test_tie_reorder_with_numeric_tolerance(self):
        # Real cases pair ORDER BY with numeric_tolerance; tie handling
        # must survive the tolerance comparison path too.
        gold = (["nome", "valor"], [("a", 10.0), ("b", 10.0), ("c", 5.0)])
        gen = (["nome", "valor"], [("b", 10.001), ("a", 10.0), ("c", 5.0)])
        assert (
            check_execution_match(
                gen,
                gold,
                gold_sql=self._SQL,
                answer_spec={"numeric_tolerance": 0.01},
            )
            is True
        )
