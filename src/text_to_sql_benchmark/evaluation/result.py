"""Data structures for evaluation results."""

from dataclasses import dataclass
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
