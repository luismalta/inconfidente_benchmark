"""Backward compatibility for previously-saved result JSONs.

The merge_results.py / analyze_results.py scripts must still
load old report files even after the runner started writing new
fields (component_f1_overall, row_f1, test_suite_match, ves).
"""

import json
from pathlib import Path

import pytest

from merge_results import build_report

LEGACY_FILE = (
    Path(__file__).parent.parent
    / "results"
    / "[claude]benchmark_results_20260312_145113.json"
)


@pytest.mark.skipif(
    not LEGACY_FILE.exists(),
    reason="legacy result file not present",
)
def test_legacy_result_loads_and_rebuilds():
    payload = json.loads(LEGACY_FILE.read_text())
    detailed = payload.get("detailed_results", [])
    assert detailed, (
        "legacy file has no detailed_results"
    )

    report = build_report(detailed)

    metrics = report["overall_metrics"]
    assert metrics["total_cases"] == len(detailed)
    # New fields should default to 0.0 since the legacy rows
    # don't carry them.
    assert metrics["component_f1_score"] == 0.0
    assert metrics["row_f1_score"] == 0.0


def test_synthetic_legacy_row_loads():
    """Even without the real file, a synthetic row missing the
    new fields must still produce a coherent report."""
    legacy_row = {
        "test_id": "E1",
        "model": "m",
        "agent": "a",
        "params_label": "default",
        "level": "Easy",
        "question": "q?",
        "generated_sql": "SELECT 1",
        "expected_sql": "SELECT 1",
        "generated_result": "[(1,)]",
        "expected_result": "[(1,)]",
        "exact_match": True,
        "execution_match": True,
    }
    report = build_report([legacy_row])

    metrics = report["overall_metrics"]
    assert metrics["exact_match_score"] == 1.0
    assert metrics["component_f1_score"] == 0.0
    assert metrics["row_f1_score"] == 0.0
