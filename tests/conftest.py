"""Shared test fixtures."""

import pytest
from text_to_sql_benchmark.evaluation.result import (
    EvaluationResult,
)


@pytest.fixture
def sample_result_pass():
    return EvaluationResult(
        test_id="E1",
        model="test-model",
        agent="TestAgent",
        params_label="default",
        level="Easy",
        question="Test question?",
        generated_sql="SELECT COUNT(*) FROM table",
        expected_sql="SELECT COUNT(*) FROM table",
        generated_result="[(42,)]",
        expected_result="[(42,)]",
        exact_match=True,
        execution_match=True,
    )


@pytest.fixture
def sample_result_fail():
    return EvaluationResult(
        test_id="M1",
        model="test-model",
        agent="TestAgent",
        params_label="default",
        level="Medium",
        question="Test question?",
        generated_sql=None,
        expected_sql="SELECT 1",
        generated_result=None,
        expected_result="[(1,)]",
        exact_match=False,
        execution_match=False,
    )
