"""Pydantic models for benchmark dataset validation."""

from pydantic import BaseModel, Field


class BenchmarkQuestion(BaseModel):
    id: str
    difficulty: str = Field(
        ..., pattern=r"^(easy|medium|hard|extra_hard)$"
    )
    input: str
    gold_sql: str
    sql_components: list[str] = []
    tables: list[str] = []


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
