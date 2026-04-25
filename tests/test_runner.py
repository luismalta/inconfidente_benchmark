"""Tests for benchmark runner."""

from unittest.mock import MagicMock

from text_to_sql_benchmark.evaluation.runner import (
    TextToSQLBenchmark,
    calculate_metrics,
)


class TestCalculateMetrics:

    def test_perfect_score(
        self, sample_result_pass
    ):
        metrics = calculate_metrics(
            [sample_result_pass, sample_result_pass]
        )
        assert metrics["exact_match_score"] == 1.0
        assert (
            metrics["execution_accuracy_score"]
            == 1.0
        )
        assert metrics["total_cases"] == 2

    def test_zero_score(self, sample_result_fail):
        metrics = calculate_metrics(
            [sample_result_fail]
        )
        assert metrics["exact_match_score"] == 0.0
        assert (
            metrics["execution_accuracy_score"]
            == 0.0
        )

    def test_empty(self):
        metrics = calculate_metrics([])
        assert metrics["total_cases"] == 0
        assert metrics["exact_match_score"] == 0.0

    def test_mixed_scores(
        self, sample_result_pass, sample_result_fail
    ):
        metrics = calculate_metrics(
            [sample_result_pass, sample_result_fail]
        )
        assert metrics["exact_match_score"] == 0.5
        assert (
            metrics["execution_accuracy_score"]
            == 0.5
        )

    def test_by_level(
        self, sample_result_pass,
        sample_result_fail,
    ):
        metrics = calculate_metrics(
            [sample_result_pass,
             sample_result_fail]
        )
        assert (
            metrics["metrics_by_level"]["Easy"][
                "exact_match_score"
            ] == 1.0
        )
        assert (
            metrics["metrics_by_level"]["Medium"][
                "exact_match_score"
            ] == 0.0
        )


class TestBenchmarkEvaluateCase:

    def test_evaluate_success(self):
        mock_agent_class = MagicMock()
        mock_agent_class.__name__ = "MockAgent"
        mock_agent_instance = MagicMock()
        mock_agent_instance.run_workflow.return_value = {
            "query": "SELECT 1"
        }
        mock_agent_class.return_value = (
            mock_agent_instance
        )

        mock_db = MagicMock()
        mock_db.execute_query.return_value = [(1,)]

        case = {
            "id": "E1",
            "difficulty": "easy",
            "input": "Test?",
            "gold_sql": "SELECT 1",
        }

        benchmark = TextToSQLBenchmark(
            test_cases=[case],
            db_connection=mock_db,
            models=["m"],
            agent_classes=[mock_agent_class],
        )

        result = benchmark.evaluate_case(
            case, "m", mock_agent_class,
            {"label": "default"},
        )

        assert result.test_id == "E1"
        assert result.execution_match is True
        assert result.exact_match is True

    def test_evaluate_agent_error(self):
        mock_agent_class = MagicMock()
        mock_agent_class.__name__ = "MockAgent"
        mock_agent_class.side_effect = Exception(
            "fail"
        )

        case = {
            "id": "E1",
            "difficulty": "easy",
            "input": "Test?",
            "gold_sql": "SELECT 1",
        }

        benchmark = TextToSQLBenchmark(
            test_cases=[case],
            db_connection=None,
            models=["m"],
            agent_classes=[mock_agent_class],
        )

        result = benchmark.evaluate_case(
            case, "m", mock_agent_class,
            {"label": "default"},
        )

        assert result.exact_match is False
        assert result.execution_match is False
        assert result.generated_sql is None

    def test_evaluate_no_db(self):
        mock_agent_class = MagicMock()
        mock_agent_class.__name__ = "MockAgent"
        mock_agent_instance = MagicMock()
        mock_agent_instance.run_workflow.return_value = {
            "query": "SELECT 1"
        }
        mock_agent_class.return_value = (
            mock_agent_instance
        )

        case = {
            "id": "E1",
            "difficulty": "easy",
            "input": "Test?",
            "gold_sql": "SELECT 1",
        }

        benchmark = TextToSQLBenchmark(
            test_cases=[case],
            db_connection=None,
            models=["m"],
            agent_classes=[mock_agent_class],
        )

        result = benchmark.evaluate_case(
            case, "m", mock_agent_class,
            {"label": "default"},
        )

        assert result.exact_match is True
        assert result.execution_match is False
        assert result.generated_result is None

    def test_run_full(self):
        mock_agent_class = MagicMock()
        mock_agent_class.__name__ = "MockAgent"
        mock_agent_instance = MagicMock()
        mock_agent_instance.run_workflow.return_value = {
            "query": "SELECT 1"
        }
        mock_agent_class.return_value = (
            mock_agent_instance
        )

        mock_db = MagicMock()
        mock_db.execute_query.return_value = [(1,)]

        cases = [
            {
                "id": "E1",
                "difficulty": "easy",
                "input": "Q1?",
                "gold_sql": "SELECT 1",
            },
            {
                "id": "E2",
                "difficulty": "easy",
                "input": "Q2?",
                "gold_sql": "SELECT 1",
            },
        ]

        benchmark = TextToSQLBenchmark(
            test_cases=cases,
            db_connection=mock_db,
            models=["m"],
            agent_classes=[mock_agent_class],
        )

        metrics = benchmark.run()
        assert metrics["total_cases"] == 2
        assert len(benchmark.results) == 2

    def test_get_report_data(self):
        mock_agent_class = MagicMock()
        mock_agent_class.__name__ = "MockAgent"
        mock_agent_instance = MagicMock()
        mock_agent_instance.run_workflow.return_value = {
            "query": "SELECT 1"
        }
        mock_agent_class.return_value = (
            mock_agent_instance
        )

        mock_db = MagicMock()
        mock_db.execute_query.return_value = [(1,)]

        cases = [
            {
                "id": "E1",
                "difficulty": "easy",
                "input": "Q1?",
                "gold_sql": "SELECT 1",
            },
        ]

        benchmark = TextToSQLBenchmark(
            test_cases=cases,
            db_connection=mock_db,
            models=["m"],
            agent_classes=[mock_agent_class],
        )

        benchmark.run()
        report = benchmark.get_report_data()

        assert "overall_metrics" in report
        assert "metrics_by_model" in report
        assert "metrics_by_agent" in report
        assert "metrics_by_combination" in report
        assert "detailed_results" in report
        assert len(report["detailed_results"]) == 1
