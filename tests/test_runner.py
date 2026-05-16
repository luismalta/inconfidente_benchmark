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
        mock_db.execute_query_with_columns.return_value = (
            ["v"], [(1,)]
        )
        mock_db.execute_query_timed.return_value = (
            ["v"], [(1,)], 0.001
        )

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
        benchmark._gold_cache = (
            benchmark._precompute_gold_results([case])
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
        mock_db.execute_query_with_columns.return_value = (
            ["v"], [(1,)]
        )
        mock_db.execute_query_timed.return_value = (
            ["v"], [(1,)], 0.001
        )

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

    def test_gold_executed_once_per_case(self):
        """The runner pre-computes gold results: each gold SQL is
        executed exactly N=len(cases) times, not multiplied by
        models × agents × params."""
        mock_agent_class = MagicMock()
        mock_agent_class.__name__ = "MockAgent"
        mock_agent_instance = MagicMock()
        mock_agent_instance.run_workflow.return_value = {
            "query": "SELECT generated()"
        }
        mock_agent_class.return_value = (
            mock_agent_instance
        )

        mock_db = MagicMock()
        mock_db.execute_query_with_columns.return_value = (
            ["v"], [(1,)]
        )
        mock_db.execute_query_timed.return_value = (
            ["v"], [(1,)], 0.001
        )

        cases = [
            {
                "id": f"E{i}",
                "difficulty": "easy",
                "input": "Q?",
                "gold_sql": f"SELECT gold_{i}()",
            }
            for i in range(3)
        ]

        benchmark = TextToSQLBenchmark(
            test_cases=cases,
            db_connection=mock_db,
            models=["m1", "m2"],
            agent_classes=[mock_agent_class],
            agent_params=[
                {"label": "a"}, {"label": "b"}
            ],
        )
        benchmark.run()

        called_sqls = [
            c.args[0]
            for c in (
                mock_db.execute_query_timed
                .call_args_list
            )
        ]
        gold_calls = [
            s for s in called_sqls
            if s.startswith("SELECT gold_")
        ]
        gen_calls = [
            s for s in called_sqls
            if s == "SELECT generated()"
        ]
        # 3 gold pre-computes (once per case) + 12
        # generated executions (3 cases × 2 models × 2
        # params).
        assert len(gold_calls) == 3
        assert len(gen_calls) == 12

    def test_parse_failure_metadata_in_report(self):
        """get_report_data exposes parse_failure_counts."""
        mock_agent_class = MagicMock()
        mock_agent_class.__name__ = "MockAgent"
        mock_agent_class.side_effect = Exception(
            "fail"
        )
        benchmark = TextToSQLBenchmark(
            test_cases=[
                {
                    "id": "E1",
                    "difficulty": "easy",
                    "input": "Q?",
                    "gold_sql": "SELECT 1",
                }
            ],
            db_connection=None,
            models=["m"],
            agent_classes=[mock_agent_class],
        )
        benchmark.run()
        report = benchmark.get_report_data()
        assert "metadata" in report
        assert (
            "parse_failure_counts"
            in report["metadata"]
        )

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
        mock_db.execute_query_with_columns.return_value = (
            ["v"], [(1,)]
        )
        mock_db.execute_query_timed.return_value = (
            ["v"], [(1,)], 0.001
        )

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


class TestRunnerPerModelParams:

    def _make_case(self, cid="q1"):
        return {
            "id": cid,
            "input": "How many rows?",
            "gold_sql": "SELECT count(*) FROM t",
            "difficulty": "easy",
        }

    def test_runner_uses_model_specific_params(self):
        """evaluate_case must be called with the model-specific merged params."""
        global_params = [
            {"label": "base", "temperature": 0.0}
        ]
        model_overrides = [
            {"model": "model-x", "label": "base", "think_budget": 99}
        ]

        bench = TextToSQLBenchmark(
            test_cases=[self._make_case()],
            db_connection=None,
            models=["model-x", "model-y"],
            agent_classes=[MagicMock(__name__="MockAgent")],
            agent_params=global_params,
            model_agent_params=model_overrides,
        )

        captured = []

        def fake_evaluate(case, model, agent_class, params):
            captured.append((model, params))
            r = MagicMock()
            r.generated_sql = "SELECT 1"
            r.exact_match = True
            r.execution_match = True
            r.component_f1_overall = 1.0
            r.row_f1 = 1.0
            r.level = "E"
            r.model = model
            r.agent = "MockAgent"
            r.params_label = params.get("label", "default")
            r.test_suite_match = None
            r.ves = 1.0
            return r

        bench.evaluate_case = fake_evaluate
        bench.run()

        model_x_params = [p for m, p in captured if m == "model-x"]
        model_y_params = [p for m, p in captured if m == "model-y"]

        assert model_x_params[0]["think_budget"] == 99
        assert "think_budget" not in model_y_params[0]
