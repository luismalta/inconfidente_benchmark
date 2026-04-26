"""Invariants over the curated benchmark dataset.

Run as plain unit tests; failures here mean the dataset itself
has drifted (duplicate IDs, an unparseable gold SQL, the metadata
distribution out of sync, etc.) and not the application code.
"""

import json
from collections import Counter
from pathlib import Path

import pytest
import sqlglot

DATASET_PATH = (
    Path(__file__).parent.parent
    / "data" / "benchmark_50_questions.json"
)


def _load_dataset():
    return json.loads(DATASET_PATH.read_text())


def _questions():
    return _load_dataset()["benchmark_questions"]


def test_dataset_file_exists():
    assert DATASET_PATH.exists()


def test_ids_are_unique():
    ids = [q["id"] for q in _questions()]
    duplicates = [
        i for i, c in Counter(ids).items() if c > 1
    ]
    assert not duplicates, (
        f"duplicate IDs: {duplicates}"
    )


def test_distribution_matches_questions():
    data = _load_dataset()
    distribution = data["benchmark_metadata"][
        "distribution"
    ]
    counts = Counter(
        q["difficulty"]
        for q in data["benchmark_questions"]
    )
    for level, expected in distribution.items():
        assert counts[level] == expected, (
            f"{level}: expected {expected} "
            f"got {counts[level]}"
        )


def test_total_questions_matches():
    data = _load_dataset()
    assert (
        data["benchmark_metadata"]["total_questions"]
        == len(data["benchmark_questions"])
    )


def test_referenced_tables_are_declared():
    data = _load_dataset()
    declared = set(
        data["benchmark_metadata"]["tables"]
    )
    for q in data["benchmark_questions"]:
        for t in q.get("tables", []):
            assert t in declared, (
                f"{q['id']} references undeclared "
                f"table {t!r}"
            )


@pytest.mark.parametrize(
    "qid",
    [q["id"] for q in _questions()],
)
def test_gold_sql_parses(qid):
    """Every gold SQL must parse with sqlglot — failures here
    mean the curated SQL has a typo or is structurally invalid."""
    q = next(
        q for q in _questions() if q["id"] == qid
    )
    sqlglot.parse_one(q["gold_sql"])


def test_answer_spec_has_known_keys():
    allowed = {
        "required_columns",
        "optional_columns",
        "numeric_tolerance",
        "row_order",
    }
    for q in _questions():
        spec = q.get("answer_spec")
        if spec is None:
            continue
        unknown = set(spec) - allowed
        assert not unknown, (
            f"{q['id']} answer_spec has unknown keys: "
            f"{unknown}"
        )
