"""Tests for dataset loading and validation."""

import json
import tempfile
from pathlib import Path

import pytest
from text_to_sql_benchmark.dataset.schema import (
    BenchmarkQuestion,
    BenchmarkDataset,
    BenchmarkMetadata,
)
from text_to_sql_benchmark.dataset.loader import (
    load_dataset,
    filter_by_difficulty,
)


class TestBenchmarkQuestion:

    def test_valid_question(self):
        q = BenchmarkQuestion(
            id="E1",
            difficulty="easy",
            input="Test question?",
            gold_sql="SELECT 1",
        )
        assert q.id == "E1"
        assert q.difficulty == "easy"

    def test_invalid_difficulty(self):
        with pytest.raises(Exception):
            BenchmarkQuestion(
                id="X1",
                difficulty="impossible",
                input="Test?",
                gold_sql="SELECT 1",
            )

    def test_optional_fields(self):
        q = BenchmarkQuestion(
            id="E1",
            difficulty="easy",
            input="Test?",
            gold_sql="SELECT 1",
        )
        assert q.sql_components == []
        assert q.tables == []

    def test_all_difficulties(self):
        for diff in [
            "easy", "medium", "hard", "extra_hard"
        ]:
            q = BenchmarkQuestion(
                id="T1",
                difficulty=diff,
                input="Test?",
                gold_sql="SELECT 1",
            )
            assert q.difficulty == diff


class TestLoadDataset:

    def test_load_valid_file(self):
        data = {
            "benchmark_metadata": {
                "name": "Test",
                "version": "1.0",
                "total_questions": 1,
                "distribution": {"easy": 1},
                "database": "test_db",
                "tables": ["t1"],
            },
            "benchmark_questions": [
                {
                    "id": "E1",
                    "difficulty": "easy",
                    "input": "Test?",
                    "gold_sql": "SELECT 1",
                    "sql_components": ["SELECT"],
                    "tables": ["t1"],
                }
            ],
        }

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump(data, f)
            tmp_path = f.name

        questions = load_dataset(tmp_path)
        assert len(questions) == 1
        assert questions[0]["id"] == "E1"

        Path(tmp_path).unlink()

    def test_file_not_found(self):
        with pytest.raises(FileNotFoundError):
            load_dataset("nonexistent.json")


class TestFilterByDifficulty:

    def test_filter(self):
        questions = [
            {"id": "E1", "difficulty": "easy"},
            {"id": "M1", "difficulty": "medium"},
            {"id": "E2", "difficulty": "easy"},
        ]
        result = filter_by_difficulty(
            questions, "easy"
        )
        assert len(result) == 2
        assert all(
            q["difficulty"] == "easy"
            for q in result
        )

    def test_filter_empty(self):
        questions = [
            {"id": "E1", "difficulty": "easy"},
        ]
        result = filter_by_difficulty(
            questions, "hard"
        )
        assert len(result) == 0
