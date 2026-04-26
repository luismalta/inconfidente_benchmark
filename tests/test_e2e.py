"""End-to-end test for the full benchmark pipeline.

A stub agent and a SQLite-backed mock connection let us exercise
``TextToSQLBenchmark.run()`` and ``get_report_data()`` without
hitting the production database.  Validates that the JSON shape
exposed downstream still contains every metric we promised.
"""

from unittest.mock import MagicMock

from text_to_sql_benchmark.evaluation.runner import (
    TextToSQLBenchmark,
)


def _stub_db():
    """Mock connection whose timed query returns a constant
    (cols, rows, time) triple."""
    db = MagicMock()
    db.execute_query_timed.return_value = (
        ["v"], [(1,)], 0.001
    )
    db.execute_query_with_columns.return_value = (
        ["v"], [(1,)]
    )
    return db


def _stub_agent_class(query: str):
    cls = MagicMock()
    cls.__name__ = "StubAgent"
    instance = MagicMock()
    instance.run_workflow.return_value = {
        "query": query
    }
    cls.return_value = instance
    return cls


def test_full_pipeline_produces_complete_report():
    cases = [
        {
            "id": "E1",
            "difficulty": "easy",
            "input": "Q1",
            "gold_sql": "SELECT v FROM t",
        },
        {
            "id": "M1",
            "difficulty": "medium",
            "input": "Q2",
            "gold_sql": "SELECT v FROM t",
            "answer_spec": {
                "required_columns": ["v"]
            },
        },
        {
            "id": "H1",
            "difficulty": "advanced",
            "input": "Q3",
            "gold_sql": "SELECT v FROM t",
            "test_suite": [
                {
                    "name": "smoke",
                    "setup_sql": [
                        "CREATE TABLE t (v INTEGER); "
                        "INSERT INTO t VALUES (1);"
                    ],
                }
            ],
        },
    ]
    benchmark = TextToSQLBenchmark(
        test_cases=cases,
        db_connection=_stub_db(),
        models=["m"],
        agent_classes=[
            _stub_agent_class("SELECT v FROM t")
        ],
    )

    benchmark.run()
    report = benchmark.get_report_data()

    assert set(report) >= {
        "overall_metrics",
        "metrics_by_model",
        "metrics_by_agent",
        "metrics_by_combination",
        "detailed_results",
        "metadata",
    }
    metrics = report["overall_metrics"]
    for key in (
        "exact_match_score",
        "execution_accuracy_score",
        "component_f1_score",
        "row_f1_score",
        "test_suite_accuracy_score",
        "test_suite_n_eligible",
        "ves_score",
    ):
        assert key in metrics

    assert "parse_failure_counts" in report["metadata"]

    detailed = report["detailed_results"]
    assert len(detailed) == 3
    for row in detailed:
        for key in (
            "test_id", "model", "agent", "params_label",
            "level", "exact_match", "execution_match",
            "component_f1_overall",
            "component_f1_breakdown", "row_f1",
            "test_suite_match", "test_suite_per_fixture",
            "gold_execution_time_s",
            "generated_execution_time_s", "ves",
        ):
            assert key in row, f"missing {key}"


def test_pipeline_with_failing_agent_does_not_crash():
    cases = [{
        "id": "E1",
        "difficulty": "easy",
        "input": "Q",
        "gold_sql": "SELECT 1",
    }]
    bad_agent = MagicMock()
    bad_agent.__name__ = "BadAgent"
    bad_agent.side_effect = RuntimeError("boom")

    benchmark = TextToSQLBenchmark(
        test_cases=cases,
        db_connection=None,
        models=["m"],
        agent_classes=[bad_agent],
    )
    benchmark.run()
    report = benchmark.get_report_data()

    assert report["overall_metrics"]["total_cases"] == 1
    assert (
        report["overall_metrics"][
            "execution_accuracy_score"
        ] == 0.0
    )
