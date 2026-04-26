"""Tests for the console + JSON reporters."""

import json
from decimal import Decimal
from pathlib import Path

from text_to_sql_benchmark.reporting.console import (
    print_summary,
)
from text_to_sql_benchmark.reporting.json_export import (
    save_results,
)


_REPORT = {
    "overall_metrics": {
        "exact_match_score": 0.5,
        "execution_accuracy_score": 0.7,
        "component_f1_score": 0.6,
        "row_f1_score": 0.65,
        "test_suite_accuracy_score": 0.8,
        "test_suite_n_eligible": 2,
        "ves_score": 1.1,
        "total_cases": 4,
        "metrics_by_level": {
            "Easy": {
                "exact_match_score": 1.0,
                "execution_accuracy_score": 1.0,
                "component_f1_score": 1.0,
                "row_f1_score": 1.0,
                "total_cases": 1,
            },
        },
    },
    "metrics_by_model": {
        "m": {
            "exact_match_score": 0.5,
            "execution_accuracy_score": 0.7,
            "component_f1_score": 0.6,
            "row_f1_score": 0.65,
            "total_cases": 4,
            "metrics_by_level": {},
        },
    },
    "metrics_by_agent": {},
    "metrics_by_combination": {},
    "detailed_results": [],
    "metadata": {
        "parse_failure_counts": {
            "normalize_sql": 1,
        },
    },
}


class TestPrintSummary:

    def test_writes_to_file_when_path_given(
        self, tmp_path
    ):
        out = tmp_path / "log.txt"
        print_summary(_REPORT, file=str(out))
        text = out.read_text()
        assert "BENCHMARK RESULTS SUMMARY" in text
        assert "Component F1" in text
        assert "Row F1" in text
        # parse failure surfaces in console output
        assert (
            "sqlglot parse failures" in text
            or "normalize_sql=1" in text
        )

    def test_writes_to_stdout_when_no_file(
        self, capsys
    ):
        print_summary(_REPORT)
        captured = capsys.readouterr()
        assert "BENCHMARK RESULTS SUMMARY" in (
            captured.out
        )


class TestSaveResults:

    def test_writes_json(self, tmp_path: Path):
        out = tmp_path / "nested" / "report.json"
        save_results(_REPORT, str(out))
        loaded = json.loads(out.read_text())
        assert (
            loaded["overall_metrics"]["total_cases"]
            == 4
        )

    def test_decimal_serialised(self, tmp_path: Path):
        report = {
            "overall_metrics": {"v": Decimal("1.5")}
        }
        out = tmp_path / "report.json"
        save_results(report, str(out))
        loaded = json.loads(out.read_text())
        assert loaded["overall_metrics"]["v"] == 1.5
