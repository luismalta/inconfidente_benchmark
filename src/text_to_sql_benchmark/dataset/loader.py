"""Load and validate benchmark datasets."""

import json
import logging
from pathlib import Path

from text_to_sql_benchmark.dataset.schema import (
    BenchmarkDataset,
)

logger = logging.getLogger(__name__)


def load_dataset(filepath: str) -> list[dict]:
    """Load benchmark questions from a JSON file.

    Args:
        filepath: Path to the JSON dataset file.

    Returns:
        List of test case dicts.

    Raises:
        FileNotFoundError: If file does not exist.
        ValidationError: If JSON structure is invalid.
    """
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(
            f"Dataset not found: {filepath}"
        )

    with open(path, "r") as f:
        data = json.load(f)

    dataset = BenchmarkDataset(**data)

    logger.info(
        "Loaded dataset: %s (%d questions)",
        dataset.benchmark_metadata.name,
        len(dataset.benchmark_questions),
    )

    return [
        q.model_dump()
        for q in dataset.benchmark_questions
    ]


def filter_by_difficulty(
    questions: list[dict],
    difficulty: str,
) -> list[dict]:
    """Filter questions by difficulty level."""
    return [
        q for q in questions
        if q["difficulty"] == difficulty
    ]
