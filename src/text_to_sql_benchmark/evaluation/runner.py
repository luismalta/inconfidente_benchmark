"""Benchmark orchestration - runs agents against
test cases and collects results."""

import logging
from dataclasses import asdict

from text_to_sql_benchmark.evaluation.metrics import (
    check_exact_match,
    check_execution_match,
)
from text_to_sql_benchmark.evaluation.result import (
    DIFFICULTY_LEVEL_MAP,
    EvaluationResult,
)

logger = logging.getLogger(__name__)


class TextToSQLBenchmark:
    """Main benchmark orchestrator.

    Runs each test case against each model+agent
    combination, computes EM and EX metrics, and
    collects structured results.
    """

    def __init__(
        self,
        test_cases: list[dict],
        db_connection=None,
        models: list[str] = None,
        agent_classes: list = None,
        agent_params: list[dict] = None,
    ):
        self.test_cases = test_cases
        self.db = db_connection
        self.models = models or []
        self.agent_classes = agent_classes or []
        self.agent_params = agent_params or [{}]
        self.results: list[EvaluationResult] = []

    def evaluate_case(
        self,
        case: dict,
        model: str,
        agent_class,
        params: dict,
    ) -> EvaluationResult:
        """Evaluate a single test case.

        1. Instantiate agent with model + params
        2. Run agent.run_workflow(question)
        3. Extract generated SQL from state["query"]
        4. Execute both SQLs against DB
        5. Compute EM and EX
        """
        question = case["input"]
        expected_sql = case["gold_sql"]
        test_id = case["id"]
        difficulty = case.get("difficulty", "unknown")
        level = DIFFICULTY_LEVEL_MAP.get(
            difficulty, difficulty
        )
        agent_name = agent_class.__name__
        params_label = params.get("label", "default")
        agent_kwargs = {
            k: v for k, v in params.items()
            if k != "label"
        }

        logger.info(
            "Evaluating %s | model=%s | agent=%s "
            "| params=%s",
            test_id, model, agent_name, params_label,
        )

        try:
            agent = agent_class(
                model=model, **agent_kwargs
            )
            response = agent.run_workflow(question)
            generated_sql = response.get("query", "")

            generated_result = None
            expected_result = None

            if self.db and generated_sql:
                try:
                    generated_result = str(
                        self.db.execute_query(
                            generated_sql
                        )
                    )
                except Exception as e:
                    logger.error(
                        "Error executing generated SQL "
                        "for %s: %s", test_id, e,
                    )

            if self.db:
                try:
                    expected_result = str(
                        self.db.execute_query(
                            expected_sql
                        )
                    )
                except Exception as e:
                    logger.error(
                        "Error executing gold SQL "
                        "for %s: %s", test_id, e,
                    )

            em = check_exact_match(
                generated_sql, expected_sql
            )
            ex = check_execution_match(
                generated_result,
                expected_result,
                gold_sql=expected_sql,
            )

            return EvaluationResult(
                test_id=test_id,
                model=model,
                agent=agent_name,
                params_label=params_label,
                level=level,
                question=question,
                generated_sql=generated_sql,
                expected_sql=expected_sql,
                generated_result=generated_result,
                expected_result=expected_result,
                exact_match=em,
                execution_match=ex,
            )

        except Exception as e:
            logger.error(
                "Error evaluating %s with %s/%s: %s",
                test_id, model, agent_name, e,
            )
            return EvaluationResult(
                test_id=test_id,
                model=model,
                agent=agent_name,
                params_label=params_label,
                level=level,
                question=question,
                generated_sql=None,
                expected_sql=expected_sql,
                generated_result=None,
                expected_result=None,
                exact_match=False,
                execution_match=False,
            )

    def run(self, max_cases: int = 0) -> dict:
        """Execute the full benchmark.

        Args:
            max_cases: Max cases per combination.
                       0 means all.

        Returns:
            dict with aggregated metrics.
        """
        cases = (
            self.test_cases[:max_cases]
            if max_cases > 0
            else self.test_cases
        )

        total = (
            len(self.models)
            * len(self.agent_classes)
            * len(self.agent_params)
            * len(cases)
        )
        logger.info(
            "Starting benchmark: %d models x "
            "%d agents x %d param sets x "
            "%d cases = %d evaluations",
            len(self.models),
            len(self.agent_classes),
            len(self.agent_params),
            len(cases),
            total,
        )

        current = 0
        for model in self.models:
            for agent_class in self.agent_classes:
                for params in self.agent_params:
                    for case in cases:
                        current += 1
                        logger.info(
                            "[%d/%d] %s | %s + %s "
                            "(%s)",
                            current, total,
                            case["id"], model,
                            agent_class.__name__,
                            params.get(
                                "label", "default"
                            ),
                        )
                        result = self.evaluate_case(
                            case, model,
                            agent_class, params,
                        )
                        self.results.append(result)

        return calculate_metrics(self.results)

    def get_report_data(self) -> dict:
        """Build the full report data structure.

        Returns dict with: overall_metrics,
        metrics_by_model, metrics_by_agent,
        metrics_by_combination, detailed_results.
        """
        by_model: dict[str, list] = {}
        by_agent: dict[str, list] = {}
        by_combo: dict[str, list] = {}

        for r in self.results:
            by_model.setdefault(
                r.model, []
            ).append(r)
            by_agent.setdefault(
                r.agent, []
            ).append(r)
            combo = (
                f"{r.model}|{r.agent}"
                f"|{r.params_label}"
            )
            by_combo.setdefault(
                combo, []
            ).append(r)

        return {
            "overall_metrics": calculate_metrics(
                self.results
            ),
            "metrics_by_model": {
                m: calculate_metrics(rs)
                for m, rs in by_model.items()
            },
            "metrics_by_agent": {
                a: calculate_metrics(rs)
                for a, rs in by_agent.items()
            },
            "metrics_by_combination": {
                c: calculate_metrics(rs)
                for c, rs in by_combo.items()
            },
            "detailed_results": [
                asdict(r) for r in self.results
            ],
        }


def calculate_metrics(
    results: list[EvaluationResult],
) -> dict:
    """Calculate aggregate metrics from results.

    Returns dict with exact_match_score,
    execution_accuracy_score, total_cases,
    and metrics_by_level.
    """
    if not results:
        return {
            "exact_match_score": 0.0,
            "execution_accuracy_score": 0.0,
            "total_cases": 0,
            "metrics_by_level": {},
        }

    total = len(results)
    em_count = sum(
        1 for r in results if r.exact_match
    )
    ex_count = sum(
        1 for r in results if r.execution_match
    )

    levels: dict[str, list] = {}
    for r in results:
        levels.setdefault(r.level, []).append(r)

    metrics_by_level = {}
    for level, level_results in levels.items():
        lt = len(level_results)
        lem = sum(
            1 for r in level_results
            if r.exact_match
        )
        lex = sum(
            1 for r in level_results
            if r.execution_match
        )
        metrics_by_level[level] = {
            "exact_match_score": lem / lt,
            "execution_accuracy_score": lex / lt,
            "total_cases": lt,
        }

    return {
        "exact_match_score": em_count / total,
        "execution_accuracy_score": (
            ex_count / total
        ),
        "total_cases": total,
        "metrics_by_level": metrics_by_level,
    }
