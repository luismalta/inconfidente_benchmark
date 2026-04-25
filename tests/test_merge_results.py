"""Tests for merge_results.py.

Uses the real benchmark result files in results/ to verify
that merging never alters existing data and that all
aggregate metrics are correctly recomputed.
"""

import copy
import json
import math
import pytest
from pathlib import Path

# ---------------------------------------------------------------------------
# We import the module under test directly (not via the installed package)
# so that tests work without reinstalling after edits.
# ---------------------------------------------------------------------------
import importlib.util
import sys

_SCRIPT = Path(__file__).parent.parent / "merge_results.py"
_spec = importlib.util.spec_from_file_location(
    "merge_results", _SCRIPT
)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

merge_files = _mod.merge_files
build_report = _mod.build_report
_calculate_metrics = _mod._calculate_metrics
_result_key = _mod._result_key

# ---------------------------------------------------------------------------
# Paths to the real result files
# ---------------------------------------------------------------------------
RESULTS_DIR = Path(__file__).parent.parent / "results"
FILE_A = RESULTS_DIR / "benchmark_results_20260330_031012.json"
FILE_B = RESULTS_DIR / "benchmark_results_20260405_230124.json"
FILE_C = RESULTS_DIR / "benchmark_results_20260406_052638.json"
REAL_FILES = [FILE_A, FILE_B, FILE_C]


def _load(path: Path) -> dict:
    with open(path) as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _approx_equal(a: float, b: float) -> bool:
    """True when two floats are equal within floating-point tolerance."""
    return math.isclose(a, b, rel_tol=1e-9)


def _recompute_metrics(results: list[dict]) -> dict:
    """Reference implementation of metric calculation for assertions."""
    return _calculate_metrics(results)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def data_a():
    return _load(FILE_A)


@pytest.fixture(scope="module")
def data_b():
    return _load(FILE_B)


@pytest.fixture(scope="module")
def data_c():
    return _load(FILE_C)


# ---------------------------------------------------------------------------
# Single-file round-trip: merging one file must reproduce
# the same detailed_results and recalculate the same metrics.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("filepath", REAL_FILES)
class TestSingleFileRoundTrip:

    def test_detailed_results_unchanged(self, filepath):
        """Rows must be bit-for-bit identical to the source."""
        original = _load(filepath)["detailed_results"]
        merged = merge_files([filepath])
        assert merged["detailed_results"] == original

    def test_total_cases_preserved(self, filepath):
        original = _load(filepath)
        merged = merge_files([filepath])
        assert (
            merged["overall_metrics"]["total_cases"]
            == original["overall_metrics"]["total_cases"]
        )

    def test_em_score_consistent(self, filepath):
        original = _load(filepath)
        merged = merge_files([filepath])
        assert _approx_equal(
            merged["overall_metrics"]["exact_match_score"],
            original["overall_metrics"]["exact_match_score"],
        )

    def test_ex_score_consistent(self, filepath):
        original = _load(filepath)
        merged = merge_files([filepath])
        assert _approx_equal(
            merged["overall_metrics"][
                "execution_accuracy_score"
            ],
            original["overall_metrics"][
                "execution_accuracy_score"
            ],
        )

    def test_model_keys_preserved(self, filepath):
        original = _load(filepath)
        merged = merge_files([filepath])
        assert set(merged["metrics_by_model"].keys()) == set(
            original["metrics_by_model"].keys()
        )

    def test_agent_keys_preserved(self, filepath):
        original = _load(filepath)
        merged = merge_files([filepath])
        assert set(merged["metrics_by_agent"].keys()) == set(
            original["metrics_by_agent"].keys()
        )

    def test_combination_keys_preserved(self, filepath):
        original = _load(filepath)
        merged = merge_files([filepath])
        assert set(
            merged["metrics_by_combination"].keys()
        ) == set(
            original["metrics_by_combination"].keys()
        )

    def test_per_model_metrics_match(self, filepath):
        original = _load(filepath)
        merged = merge_files([filepath])
        for model, orig_m in original[
            "metrics_by_model"
        ].items():
            merged_m = merged["metrics_by_model"][model]
            assert merged_m["total_cases"] == orig_m[
                "total_cases"
            ]
            assert _approx_equal(
                merged_m["exact_match_score"],
                orig_m["exact_match_score"],
            )
            assert _approx_equal(
                merged_m["execution_accuracy_score"],
                orig_m["execution_accuracy_score"],
            )

    def test_per_level_metrics_match(self, filepath):
        original = _load(filepath)
        merged = merge_files([filepath])
        orig_levels = original["overall_metrics"][
            "metrics_by_level"
        ]
        merged_levels = merged["overall_metrics"][
            "metrics_by_level"
        ]
        assert set(merged_levels.keys()) == set(
            orig_levels.keys()
        )
        for level, orig_lm in orig_levels.items():
            m_lm = merged_levels[level]
            assert m_lm["total_cases"] == orig_lm[
                "total_cases"
            ]
            assert _approx_equal(
                m_lm["exact_match_score"],
                orig_lm["exact_match_score"],
            )


# ---------------------------------------------------------------------------
# Two-file merge: FILE_A and FILE_B have no overlapping
# model/agent/params combinations.
# ---------------------------------------------------------------------------

class TestTwoFileMerge:

    @pytest.fixture(scope="class")
    def merged_ab(self):
        return merge_files([FILE_A, FILE_B])

    def test_total_cases_is_sum(
        self, merged_ab, data_a, data_b
    ):
        expected = (
            data_a["overall_metrics"]["total_cases"]
            + data_b["overall_metrics"]["total_cases"]
        )
        assert (
            merged_ab["overall_metrics"]["total_cases"]
            == expected
        )

    def test_detailed_results_count(
        self, merged_ab, data_a, data_b
    ):
        expected = (
            len(data_a["detailed_results"])
            + len(data_b["detailed_results"])
        )
        assert len(merged_ab["detailed_results"]) == expected

    def test_detailed_results_order_preserved(
        self, merged_ab, data_a, data_b
    ):
        """FILE_A rows come first, then FILE_B rows."""
        a_rows = data_a["detailed_results"]
        b_rows = data_b["detailed_results"]
        combined = merged_ab["detailed_results"]
        assert combined[: len(a_rows)] == a_rows
        assert combined[len(a_rows) :] == b_rows

    def test_no_row_mutation(self, merged_ab, data_a, data_b):
        """Every row in the merged output is identical
        to its counterpart in the source files."""
        source_by_key = {}
        for r in data_a["detailed_results"]:
            source_by_key[_result_key(r)] = r
        for r in data_b["detailed_results"]:
            source_by_key[_result_key(r)] = r

        for row in merged_ab["detailed_results"]:
            key = _result_key(row)
            assert row == source_by_key[key], (
                f"Row {key} was mutated during merge"
            )

    def test_model_keys_union(
        self, merged_ab, data_a, data_b
    ):
        expected_models = set(
            data_a["metrics_by_model"].keys()
        ) | set(data_b["metrics_by_model"].keys())
        assert (
            set(merged_ab["metrics_by_model"].keys())
            == expected_models
        )

    def test_agent_keys_union(
        self, merged_ab, data_a, data_b
    ):
        expected_agents = set(
            data_a["metrics_by_agent"].keys()
        ) | set(data_b["metrics_by_agent"].keys())
        assert (
            set(merged_ab["metrics_by_agent"].keys())
            == expected_agents
        )

    def test_combination_keys_union(
        self, merged_ab, data_a, data_b
    ):
        expected = set(
            data_a["metrics_by_combination"].keys()
        ) | set(data_b["metrics_by_combination"].keys())
        assert (
            set(merged_ab["metrics_by_combination"].keys())
            == expected
        )

    def test_per_combination_metrics_unchanged(
        self, merged_ab, data_a, data_b
    ):
        """Metrics for each individual combination must
        match the original file — merging must not blend
        numbers from different combinations."""
        for combo, orig_m in data_a[
            "metrics_by_combination"
        ].items():
            merged_m = merged_ab[
                "metrics_by_combination"
            ][combo]
            assert merged_m["total_cases"] == orig_m[
                "total_cases"
            ]
            assert _approx_equal(
                merged_m["exact_match_score"],
                orig_m["exact_match_score"],
            )
            assert _approx_equal(
                merged_m["execution_accuracy_score"],
                orig_m["execution_accuracy_score"],
            )

        for combo, orig_m in data_b[
            "metrics_by_combination"
        ].items():
            merged_m = merged_ab[
                "metrics_by_combination"
            ][combo]
            assert merged_m["total_cases"] == orig_m[
                "total_cases"
            ]

    def test_overall_em_recomputed_correctly(
        self, merged_ab, data_a, data_b
    ):
        """EM score must equal (#EM_A + #EM_B) / (N_A + N_B)."""
        n_a = data_a["overall_metrics"]["total_cases"]
        n_b = data_b["overall_metrics"]["total_cases"]
        em_a = round(
            data_a["overall_metrics"][
                "exact_match_score"
            ] * n_a
        )
        em_b = round(
            data_b["overall_metrics"][
                "exact_match_score"
            ] * n_b
        )
        expected_em = (em_a + em_b) / (n_a + n_b)
        assert _approx_equal(
            merged_ab["overall_metrics"][
                "exact_match_score"
            ],
            expected_em,
        )


# ---------------------------------------------------------------------------
# Three-file merge (all available result files)
# ---------------------------------------------------------------------------

class TestThreeFileMerge:

    @pytest.fixture(scope="class")
    def merged_abc(self):
        return merge_files([FILE_A, FILE_B, FILE_C])

    def test_total_cases(
        self, merged_abc, data_a, data_b, data_c
    ):
        expected = sum(
            d["overall_metrics"]["total_cases"]
            for d in [data_a, data_b, data_c]
        )
        assert (
            merged_abc["overall_metrics"]["total_cases"]
            == expected
        )

    def test_detailed_results_count(
        self, merged_abc, data_a, data_b, data_c
    ):
        expected = sum(
            len(d["detailed_results"])
            for d in [data_a, data_b, data_c]
        )
        assert (
            len(merged_abc["detailed_results"])
            == expected
        )

    def test_no_row_mutation(
        self, merged_abc, data_a, data_b, data_c
    ):
        source_by_key = {}
        for d in [data_a, data_b, data_c]:
            for r in d["detailed_results"]:
                source_by_key[_result_key(r)] = r

        for row in merged_abc["detailed_results"]:
            key = _result_key(row)
            assert row == source_by_key[key], (
                f"Row {key} was mutated during merge"
            )

    def test_report_structure(self, merged_abc):
        assert set(merged_abc.keys()) == {
            "overall_metrics",
            "metrics_by_model",
            "metrics_by_agent",
            "metrics_by_combination",
            "detailed_results",
        }

    def test_metrics_match_manual_recompute(
        self, merged_abc
    ):
        """Metrics must equal what _calculate_metrics
        produces when called directly on the same rows."""
        rows = merged_abc["detailed_results"]
        expected = _calculate_metrics(rows)
        actual = merged_abc["overall_metrics"]
        assert actual["total_cases"] == expected[
            "total_cases"
        ]
        assert _approx_equal(
            actual["exact_match_score"],
            expected["exact_match_score"],
        )
        assert _approx_equal(
            actual["execution_accuracy_score"],
            expected["execution_accuracy_score"],
        )


# ---------------------------------------------------------------------------
# Duplicate detection
# ---------------------------------------------------------------------------

class TestDuplicateDetection:

    def test_same_file_twice_raises(self):
        with pytest.raises(ValueError, match="Duplicate"):
            merge_files([FILE_A, FILE_A])

    def test_same_file_twice_with_flag(self):
        """With allow_duplicates=True the merge succeeds
        and doubles the row count."""
        original = _load(FILE_A)
        merged = merge_files(
            [FILE_A, FILE_A], allow_duplicates=True
        )
        orig_n = original["overall_metrics"]["total_cases"]
        assert (
            merged["overall_metrics"]["total_cases"]
            == orig_n * 2
        )

    def test_duplicate_does_not_affect_metrics_ratio(self):
        """Doubling every row should preserve EM/EX ratios."""
        original = _load(FILE_A)
        merged = merge_files(
            [FILE_A, FILE_A], allow_duplicates=True
        )
        assert _approx_equal(
            merged["overall_metrics"]["exact_match_score"],
            original["overall_metrics"][
                "exact_match_score"
            ],
        )
        assert _approx_equal(
            merged["overall_metrics"][
                "execution_accuracy_score"
            ],
            original["overall_metrics"][
                "execution_accuracy_score"
            ],
        )


# ---------------------------------------------------------------------------
# Missing file
# ---------------------------------------------------------------------------

class TestMissingFile:

    def test_missing_file_raises(self, tmp_path):
        ghost = tmp_path / "nonexistent.json"
        with pytest.raises(FileNotFoundError):
            merge_files([ghost])

    def test_valid_files_plus_missing_raises(
        self, tmp_path
    ):
        ghost = tmp_path / "nonexistent.json"
        with pytest.raises(FileNotFoundError):
            merge_files([FILE_A, ghost])


# ---------------------------------------------------------------------------
# build_report unit tests (independent of file I/O)
# ---------------------------------------------------------------------------

def _make_row(
    test_id="E1",
    model="m",
    agent="A",
    params_label="default",
    level="Easy",
    exact_match=True,
    execution_match=True,
) -> dict:
    return {
        "test_id": test_id,
        "model": model,
        "agent": agent,
        "params_label": params_label,
        "level": level,
        "question": "Q?",
        "generated_sql": "SELECT 1",
        "expected_sql": "SELECT 1",
        "generated_result": "[(1,)]",
        "expected_result": "[(1,)]",
        "exact_match": exact_match,
        "execution_match": execution_match,
    }


class TestBuildReport:

    def test_structure(self):
        report = build_report([_make_row()])
        assert set(report.keys()) == {
            "overall_metrics",
            "metrics_by_model",
            "metrics_by_agent",
            "metrics_by_combination",
            "detailed_results",
        }

    def test_detailed_results_identity(self):
        rows = [_make_row("E1"), _make_row("E2")]
        report = build_report(rows)
        assert report["detailed_results"] is rows

    def test_overall_metrics_single_pass(self):
        report = build_report([_make_row()])
        assert report["overall_metrics"] == {
            "exact_match_score": 1.0,
            "execution_accuracy_score": 1.0,
            "component_f1_score": 0.0,
            "row_f1_score": 0.0,
            "total_cases": 1,
            "metrics_by_level": {
                "Easy": {
                    "exact_match_score": 1.0,
                    "execution_accuracy_score": 1.0,
                    "component_f1_score": 0.0,
                    "row_f1_score": 0.0,
                    "total_cases": 1,
                }
            },
        }

    def test_metrics_by_model(self):
        rows = [
            _make_row(
                model="m1",
                exact_match=True,
                execution_match=True,
            ),
            _make_row(
                model="m2",
                exact_match=False,
                execution_match=False,
            ),
        ]
        report = build_report(rows)
        assert (
            report["metrics_by_model"]["m1"][
                "exact_match_score"
            ] == 1.0
        )
        assert (
            report["metrics_by_model"]["m2"][
                "exact_match_score"
            ] == 0.0
        )

    def test_metrics_by_agent(self):
        rows = [
            _make_row(agent="Din"),
            _make_row(
                agent="React",
                exact_match=False,
                execution_match=False,
            ),
        ]
        report = build_report(rows)
        assert (
            report["metrics_by_agent"]["Din"][
                "exact_match_score"
            ] == 1.0
        )
        assert (
            report["metrics_by_agent"]["React"][
                "exact_match_score"
            ] == 0.0
        )

    def test_combination_key_format(self):
        row = _make_row(
            model="m", agent="A", params_label="p"
        )
        report = build_report([row])
        assert "m|A|p" in report["metrics_by_combination"]

    def test_empty_results(self):
        report = build_report([])
        assert report["overall_metrics"]["total_cases"] == 0
        assert report["detailed_results"] == []
        assert report["metrics_by_model"] == {}
        assert report["metrics_by_agent"] == {}
        assert report["metrics_by_combination"] == {}

    def test_mixed_levels(self):
        rows = [
            _make_row(
                test_id="E1",
                level="Easy",
                exact_match=True,
                execution_match=True,
            ),
            _make_row(
                test_id="M1",
                level="Medium",
                exact_match=False,
                execution_match=False,
            ),
        ]
        report = build_report(rows)
        levels = report["overall_metrics"][
            "metrics_by_level"
        ]
        assert levels["Easy"]["total_cases"] == 1
        assert levels["Medium"]["total_cases"] == 1
        assert (
            levels["Easy"]["exact_match_score"] == 1.0
        )
        assert (
            levels["Medium"]["exact_match_score"] == 0.0
        )
