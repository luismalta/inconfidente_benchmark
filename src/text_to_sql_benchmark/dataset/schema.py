"""Pydantic models for benchmark dataset validation."""

from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator


class AnswerSpec(BaseModel):
    """Optional contract for how the result of a question should be
    matched against the gold result.

    Lets dataset authors declare which output columns are required
    vs. optional, what numeric tolerance applies, and whether row
    order matters. The execution comparator falls back to legacy
    behavior when ``answer_spec`` is absent.
    """

    required_columns: list[str] = []
    optional_columns: list[str] = []
    numeric_tolerance: float = 0.0
    row_order: Optional[Literal["ordered", "irrelevant"]] = None


class TestFixture(BaseModel):
    """A self-contained SQLite fixture used for Test Suite Accuracy
    (Zhong et al., 2020). Each fixture distinguishes the gold query
    from semantically-close-but-wrong alternatives."""

    name: str
    setup_sql: list[str]
    description: str = ""


class BenchmarkQuestion(BaseModel):
    id: str
    difficulty: str = Field(
        ..., pattern=r"^(easy|medium|hard)$"
    )
    input: str
    gold_sql: str
    sql_components: list[str] = []
    tables: list[str] = []
    answer_spec: Optional[AnswerSpec] = None
    test_suite: list[TestFixture] = []


class BenchmarkMetadata(BaseModel):
    name: str
    version: str
    total_questions: int
    distribution: dict[str, int]
    database: str
    tables: list[str]
    description: str = ""


class BenchmarkDataset(BaseModel):
    benchmark_metadata: BenchmarkMetadata
    benchmark_questions: list[BenchmarkQuestion]

    @model_validator(mode="after")
    def _validate_total_questions(self):
        actual = len(self.benchmark_questions)
        declared = self.benchmark_metadata.total_questions
        if actual != declared:
            raise ValueError(
                f"total_questions={declared} but "
                f"{actual} questions found in benchmark_questions"
            )
        return self
