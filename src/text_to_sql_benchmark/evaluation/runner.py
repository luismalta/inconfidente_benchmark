"""Benchmark orchestration - runs agents against
test cases and collects results."""

import logging
from dataclasses import asdict
from typing import Optional

from text_to_sql_benchmark.evaluation.metrics import (
    check_component_f1,
    check_exact_match,
    check_execution_match,
    check_row_f1,
    compute_ves,
    get_parse_failure_stats,
    reset_parse_failure_stats,
)
from text_to_sql_benchmark.evaluation.result import (
    DIFFICULTY_LEVEL_MAP,
    EvaluationResult,
)
from text_to_sql_benchmark.evaluation.test_suite import (
    execute_test_suite,
)

logger = logging.getLogger(__name__)

NULL_RATE_EXCLUSION_THRESHOLD = 0.5


class TextToSQLBenchmark:
    """Main benchmark orchestrator.

    Iterates over models × agents × agent_params × cases.
    Pre-computes every gold SQL once at the start of ``run()``
    so that gold and generated results are always compared
    against the same DB snapshot (mitigates T7 in the plan).
    """

    def __init__(
        self,
        test_cases: list[dict],
        db_connection=None,
        models: list[str] = None,
        agent_classes: list = None,
        agent_params: list[dict] = None,
        ves_repeats: int = 1,
    ):
        self.test_cases = test_cases
        self.db = db_connection
        self.models = models or []
        self.agent_classes = agent_classes or []
        self.agent_params = agent_params or [{}]
        self.results: list[EvaluationResult] = []
        self._gold_cache: dict = {}
        self._gold_times: dict[str, float] = {}
        self.ves_repeats = max(1, int(ves_repeats))

    def _precompute_gold_results(
        self, cases: list[dict]
    ) -> dict[str, Optional[tuple]]:
        """Run every gold SQL once and cache (cols, rows).

        Generated SQLs are later compared against this snapshot
        rather than against a fresh execution per case, so any DB
        churn during the run cannot drift gold vs generated apart.
        Also captures the median gold execution time for VES.
        """
        cache: dict[str, Optional[tuple]] = {}
        self._gold_times = {}
        if self.db is None:
            for case in cases:
                cache[case["id"]] = None
            return cache

        for case in cases:
            tid = case["id"]
            try:
                cols, rows, gold_time = (
                    self.db.execute_query_timed(
                        case["gold_sql"],
                        repeats=self.ves_repeats,
                    )
                )
                cache[tid] = (cols, rows)
                self._gold_times[tid] = gold_time
            except Exception as e:
                logger.error(
                    "Gold SQL failed for %s: %s",
                    tid, e,
                )
                cache[tid] = None
        logger.info(
            "Pre-computed %d gold results",
            sum(
                1 for v in cache.values()
                if v is not None
            ),
        )
        return cache

    def evaluate_case(
        self,
        case: dict,
        model: str,
        agent_class,
        params: dict,
    ) -> EvaluationResult:
        """Evaluate a single test case.

        Reads the cached gold result; only the generated SQL is
        executed against the live DB.  Computes EM, EX with
        answer_spec, plus component F1 and row F1.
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
        answer_spec = case.get("answer_spec")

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

            generated_payload = None
            generated_result_repr = None
            generated_time_s = 0.0
            if self.db is not None and generated_sql:
                try:
                    cols, rows, generated_time_s = (
                        self.db.execute_query_timed(
                            generated_sql,
                            repeats=self.ves_repeats,
                        )
                    )
                    generated_payload = (cols, rows)
                    generated_result_repr = str(rows)
                except Exception as e:
                    logger.error(
                        "Error executing generated SQL "
                        "for %s: %s", test_id, e,
                    )

            expected_payload = self._gold_cache.get(
                test_id
            )
            expected_result_repr = (
                str(expected_payload[1])
                if expected_payload is not None
                else None
            )

            em = check_exact_match(
                generated_sql, expected_sql
            )
            ex = check_execution_match(
                generated_payload,
                expected_payload,
                gold_sql=expected_sql,
                answer_spec=answer_spec,
            )
            comp_f1 = check_component_f1(
                generated_sql, expected_sql
            )
            row_f1 = check_row_f1(
                generated_payload,
                expected_payload,
                answer_spec=answer_spec,
            )
            ts_match, ts_per_fixture = execute_test_suite(
                expected_sql,
                generated_sql,
                case.get("test_suite") or [],
            )
            gold_time_s = self._gold_times.get(
                test_id, 0.0
            )
            ves = compute_ves(
                ex, gold_time_s, generated_time_s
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
                generated_result=generated_result_repr,
                expected_result=expected_result_repr,
                exact_match=em,
                execution_match=ex,
                component_f1_overall=comp_f1.get(
                    "overall", 0.0
                ),
                component_f1_breakdown={
                    k: v for k, v in comp_f1.items()
                    if k != "overall"
                },
                row_f1=row_f1,
                test_suite_match=ts_match,
                test_suite_per_fixture=list(
                    ts_per_fixture
                ),
                gold_execution_time_s=gold_time_s,
                generated_execution_time_s=(
                    generated_time_s
                ),
                ves=ves,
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

        reset_parse_failure_stats()
        self._gold_cache = self._precompute_gold_results(
            cases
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
        metrics_by_combination, detailed_results, and
        metadata (parse failure counts).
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

        excluded_combos: dict[str, dict] = {}
        kept_results: list = []
        for combo, rs in by_combo.items():
            n = len(rs)
            null_n = sum(1 for r in rs if not r.generated_sql)
            if n and null_n / n >= NULL_RATE_EXCLUSION_THRESHOLD:
                excluded_combos[combo] = {
                    "total_cases": n,
                    "null_count": null_n,
                    "null_rate": null_n / n,
                    "reason": (
                        "null_rate>="
                        f"{NULL_RATE_EXCLUSION_THRESHOLD}"
                    ),
                }
            else:
                kept_results.extend(rs)

        kept_by_model: dict[str, list] = {}
        kept_by_agent: dict[str, list] = {}
        for r in kept_results:
            kept_by_model.setdefault(
                r.model, []
            ).append(r)
            kept_by_agent.setdefault(
                r.agent, []
            ).append(r)

        return {
            "overall_metrics": calculate_metrics(
                self.results
            ),
            "overall_metrics_filtered": calculate_metrics(
                kept_results
            ),
            "metrics_by_model": {
                m: calculate_metrics(rs)
                for m, rs in by_model.items()
            },
            "metrics_by_agent": {
                a: calculate_metrics(rs)
                for a, rs in by_agent.items()
            },
            "metrics_by_model_filtered": {
                m: calculate_metrics(rs)
                for m, rs in kept_by_model.items()
            },
            "metrics_by_agent_filtered": {
                a: calculate_metrics(rs)
                for a, rs in kept_by_agent.items()
            },
            "metrics_by_combination": {
                c: calculate_metrics(rs)
                for c, rs in by_combo.items()
            },
            "excluded_configurations": excluded_combos,
            "detailed_results": [
                asdict(r) for r in self.results
            ],
            "metadata": {
                "parse_failure_counts": (
                    get_parse_failure_stats()
                ),
                "null_rate_exclusion_threshold": (
                    NULL_RATE_EXCLUSION_THRESHOLD
                ),
            },
        }


def _ts_score(results) -> tuple[float, int]:
    """Test Suite Accuracy: pass-rate over results that have a
    non-None ``test_suite_match``.  Returns (score, n_eligible)."""
    eligible = [
        r for r in results
        if getattr(r, "test_suite_match", None) is not None
    ]
    if not eligible:
        return 0.0, 0
    passes = sum(
        1 for r in eligible if r.test_suite_match
    )
    return passes / len(eligible), len(eligible)


def calculate_metrics(
    results: list[EvaluationResult],
) -> dict:
    """Calculate aggregate metrics from results."""
    if not results:
        return {
            "exact_match_score": 0.0,
            "execution_accuracy_score": 0.0,
            "component_f1_score": 0.0,
            "row_f1_score": 0.0,
            "test_suite_accuracy_score": 0.0,
            "test_suite_n_eligible": 0,
            "ves_score": 0.0,
            "total_cases": 0,
            "null_count": 0,
            "null_rate": 0.0,
            "metrics_by_level": {},
        }

    total = len(results)
    em_count = sum(
        1 for r in results if r.exact_match
    )
    ex_count = sum(
        1 for r in results if r.execution_match
    )
    null_count = sum(
        1 for r in results if not r.generated_sql
    )
    comp_f1_sum = sum(
        r.component_f1_overall for r in results
    )
    row_f1_sum = sum(r.row_f1 for r in results)
    ts_score, ts_n = _ts_score(results)
    ves_sum = sum(getattr(r, "ves", 0.0) for r in results)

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
        lcf = sum(
            r.component_f1_overall
            for r in level_results
        )
        lrf = sum(
            r.row_f1 for r in level_results
        )
        lts, ltsn = _ts_score(level_results)
        lves = sum(
            getattr(r, "ves", 0.0)
            for r in level_results
        )
        metrics_by_level[level] = {
            "exact_match_score": lem / lt,
            "execution_accuracy_score": lex / lt,
            "component_f1_score": lcf / lt,
            "row_f1_score": lrf / lt,
            "test_suite_accuracy_score": lts,
            "test_suite_n_eligible": ltsn,
            "ves_score": lves / lt,
            "total_cases": lt,
        }

    return {
        "exact_match_score": em_count / total,
        "execution_accuracy_score": ex_count / total,
        "component_f1_score": comp_f1_sum / total,
        "row_f1_score": row_f1_sum / total,
        "test_suite_accuracy_score": ts_score,
        "test_suite_n_eligible": ts_n,
        "ves_score": ves_sum / total,
        "total_cases": total,
        "null_count": null_count,
        "null_rate": null_count / total,
        "metrics_by_level": metrics_by_level,
    }
