"""Data structures for evaluation results."""

from dataclasses import dataclass, field
from typing import Optional


DIFFICULTY_LEVEL_MAP = {
    "easy": "Easy",
    "medium": "Medium",
    "advanced": "Advanced",
    "hard": "Advanced",
    "extra_hard": "Advanced",
}


@dataclass
class EvaluationResult:
    """Result of evaluating a single test case."""

    test_id: str
    model: str
    agent: str
    params_label: str
    level: str
    question: str
    generated_sql: Optional[str]
    expected_sql: str
    generated_result: Optional[str]
    expected_result: Optional[str]
    exact_match: bool
    execution_match: bool
    component_f1_overall: float = 0.0
    component_f1_breakdown: dict = field(
        default_factory=dict
    )
    row_f1: float = 0.0
    # Test Suite Accuracy (None when no fixtures defined or
    # the SQL is not transpilable to SQLite).
    test_suite_match: Optional[bool] = None
    test_suite_per_fixture: list = field(
        default_factory=list
    )
    # VES (BIRD-style efficiency score)
    gold_execution_time_s: float = 0.0
    generated_execution_time_s: float = 0.0
    ves: float = 0.0
