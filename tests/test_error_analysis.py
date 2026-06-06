"""Unit tests for reporting/error_analysis.py."""

from text_to_sql_benchmark.evaluation.result import EvaluationResult
from text_to_sql_benchmark.reporting.error_analysis import (
    classify_result,
    error_taxonomy,
    by_model_error_type,
    by_difficulty_error_type,
    by_sql_feature_error_type,
    by_table_error_type,
    by_persona_error_type,
    weakness_report,
)


def _r(
    *,
    generated_sql=None,
    generated_result=None,
    execution_match=False,
    exact_match=False,
    model="modelA",
    agent="AgentX",
    params_label="default",
    level="Easy",
    test_id="T1",
    sql_features=None,
    tables=None,
    persona=None,
    phrasing_style=None,
) -> EvaluationResult:
    return EvaluationResult(
        test_id=test_id,
        model=model,
        agent=agent,
        params_label=params_label,
        level=level,
        question="q",
        generated_sql=generated_sql,
        expected_sql="SELECT 1",
        generated_result=generated_result,
        expected_result=None,
        exact_match=exact_match,
        execution_match=execution_match,
        persona=persona,
        phrasing_style=phrasing_style,
        sql_features=sql_features or [],
        tables=tables or [],
    )


# ---------------------------------------------------------------------------
# classify_result
# ---------------------------------------------------------------------------


def test_classify_success():
    r = _r(
        generated_sql="SELECT 1",
        generated_result="[(1,)]",
        execution_match=True,
    )
    assert classify_result(r) == "success"


def test_classify_null_sql():
    r = _r(generated_sql=None)
    assert classify_result(r) == "null_sql"

    r2 = _r(generated_sql="")
    assert classify_result(r2) == "null_sql"


def test_classify_exec_error():
    r = _r(generated_sql="SELECT bad", generated_result=None)
    assert classify_result(r) == "exec_error"


def test_classify_reasoning_failure():
    r = _r(
        generated_sql="SELECT 2",
        generated_result="[(2,)]",
        execution_match=False,
    )
    assert classify_result(r) == "reasoning_failure"


# ---------------------------------------------------------------------------
# error_taxonomy
# ---------------------------------------------------------------------------


def test_error_taxonomy_counts():
    results = [
        _r(generated_sql="s", generated_result="r", execution_match=True),
        _r(generated_sql=None),
        _r(generated_sql="bad", generated_result=None),
        _r(generated_sql="s", generated_result="r", execution_match=False),
        _r(generated_sql="s", generated_result="r", execution_match=False),
    ]
    taxonomy = error_taxonomy(results)
    by_type = {row["type"]: row for row in taxonomy}

    assert by_type["success"]["count"] == 1
    assert by_type["null_sql"]["count"] == 1
    assert by_type["exec_error"]["count"] == 1
    assert by_type["reasoning_failure"]["count"] == 2
    assert abs(by_type["reasoning_failure"]["rate"] - 0.4) < 1e-9


def test_error_taxonomy_empty():
    rows = error_taxonomy([])
    assert all(r["count"] == 0 for r in rows)
    assert all(r["rate"] == 0.0 for r in rows)


# ---------------------------------------------------------------------------
# by_model_error_type
# ---------------------------------------------------------------------------


def test_by_model_error_type_order():
    results = [
        # modelA: 1 success, 1 reasoning_failure
        _r(
            model="modelA",
            generated_sql="s",
            generated_result="r",
            execution_match=True,
        ),
        _r(
            model="modelA",
            generated_sql="s",
            generated_result="r",
            execution_match=False,
        ),
        # modelB: 2 reasoning_failure — should come first
        _r(
            model="modelB",
            generated_sql="s",
            generated_result="r",
            execution_match=False,
        ),
        _r(
            model="modelB",
            generated_sql="s",
            generated_result="r",
            execution_match=False,
        ),
    ]
    rows = by_model_error_type(results)
    assert rows[0]["model"] == "modelB"
    assert rows[0]["reasoning_failure"] == 2
    assert rows[1]["model"] == "modelA"


def test_by_model_error_type_rates_sum_to_one():
    results = [
        _r(model="m", generated_sql=None),
        _r(model="m", generated_sql="x", generated_result=None),
        _r(
            model="m",
            generated_sql="x",
            generated_result="r",
            execution_match=False,
        ),
        _r(
            model="m",
            generated_sql="x",
            generated_result="r",
            execution_match=True,
        ),
    ]
    rows = by_model_error_type(results)
    assert len(rows) == 1
    row = rows[0]
    total_rate = (
        row["null_sql_rate"]
        + row["exec_error_rate"]
        + row["reasoning_failure_rate"]
        + row["success_rate"]
    )
    assert abs(total_rate - 1.0) < 1e-9


# ---------------------------------------------------------------------------
# by_difficulty_error_type
# ---------------------------------------------------------------------------


def test_by_difficulty_error_type_order():
    results = [
        _r(level="Hard", generated_sql=None),
        _r(level="Easy", generated_sql=None),
        _r(level="Medium", generated_sql=None),
    ]
    rows = by_difficulty_error_type(results)
    assert [r["level"] for r in rows] == ["Easy", "Medium", "Hard"]


# ---------------------------------------------------------------------------
# by_sql_feature_error_type — fan-out
# ---------------------------------------------------------------------------


def test_by_sql_feature_fan_out():
    # One result with 2 features → each feature gets 1 count
    results = [
        _r(
            generated_sql="s",
            generated_result="r",
            execution_match=False,
            sql_features=["JOIN", "GROUP BY"],
        ),
    ]
    rows = by_sql_feature_error_type(results)
    features = {r["sql_feature"] for r in rows}
    assert features == {"JOIN", "GROUP BY"}
    for row in rows:
        assert row["reasoning_failure"] == 1
        assert row["total"] == 1


def test_by_sql_feature_empty_lists():
    results = [_r(sql_features=[])]
    rows = by_sql_feature_error_type(results)
    assert rows == []


# ---------------------------------------------------------------------------
# by_table_error_type — fan-out
# ---------------------------------------------------------------------------


def test_by_table_fan_out():
    results = [
        _r(generated_sql=None, tables=["contrato", "empenho"]),
    ]
    rows = by_table_error_type(results)
    tables = {r["table"] for r in rows}
    assert tables == {"contrato", "empenho"}
    for row in rows:
        assert row["null_sql"] == 1


# ---------------------------------------------------------------------------
# by_persona_error_type — skips None
# ---------------------------------------------------------------------------


def test_by_persona_skips_none():
    results = [
        _r(persona=None, generated_sql=None),
        _r(persona="gestor", generated_sql="s", generated_result="r"),
    ]
    rows = by_persona_error_type(results)
    assert len(rows) == 1
    assert rows[0]["persona"] == "gestor"


# ---------------------------------------------------------------------------
# weakness_report
# ---------------------------------------------------------------------------


def test_weakness_report_structure():
    results = [
        _r(
            model="m1",
            agent="a",
            params_label="p",
            generated_sql="s",
            generated_result="r",
            execution_match=False,
            sql_features=["JOIN"],
            tables=["t1"],
        ),
        _r(
            model="m1",
            agent="a",
            params_label="p",
            generated_sql=None,
        ),
    ]
    report = weakness_report(results)
    assert "infrastructure_worst" in report
    assert "schema_worst" in report
    assert "reasoning_worst" in report
    assert "reasoning_worst_table" in report
    assert isinstance(report["infrastructure_worst"], list)
    assert isinstance(report["reasoning_worst"], list)


def test_weakness_report_empty():
    report = weakness_report([])
    assert report["infrastructure_worst"] == []
    assert report["reasoning_worst"] == []
