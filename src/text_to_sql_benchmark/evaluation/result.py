"""Data structures for evaluation results."""

from dataclasses import dataclass, field
from typing import Optional


DIFFICULTY_LEVEL_MAP = {
    "easy": "Easy",
    "medium": "Medium",
    "hard": "Hard",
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
    # Dataset metadata
    persona: Optional[str] = None
    phrasing_style: Optional[str] = None
    sql_features: list = field(default_factory=list)
    tables: list = field(default_factory=list)
    # VES (BIRD-style efficiency score)
    gold_execution_time_s: float = 0.0
    generated_execution_time_s: float = 0.0
    ves: float = 0.0
