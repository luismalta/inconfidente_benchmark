#!/usr/bin/env python3
"""Merge multiple benchmark result JSON files into one.

Combines the detailed_results from each input file and
recalculates all aggregate metrics (overall, by model,
by agent, by combination) exactly as the benchmark runner
would produce them.

Usage:
    uv run python merge_results.py file1.json file2.json \\
        -o results/merged.json
"""

import argparse
import json
import sys
from pathlib import Path


def _calculate_metrics(results: list[dict]) -> dict:
    """Recalculate aggregate metrics from a list of
    detailed result dicts.

    Mirrors runner.py:calculate_metrics() but operates
    on plain dicts instead of EvaluationResult dataclasses.
    Component F1 / Row F1 / VES default to 0.0 when the row
    is from a v1 result file that didn't track them.
    """
    if not results:
        return {
            "exact_match_score": 0.0,
            "execution_accuracy_score": 0.0,
            "component_f1_score": 0.0,
            "row_f1_score": 0.0,
            "total_cases": 0,
            "metrics_by_level": {},
        }

    total = len(results)
    em_count = sum(
        1 for r in results if r["exact_match"]
    )
    ex_count = sum(
        1 for r in results if r["execution_match"]
    )
    comp_f1_sum = sum(
        float(r.get("component_f1_overall") or 0.0)
        for r in results
    )
    row_f1_sum = sum(
        float(r.get("row_f1") or 0.0) for r in results
    )

    levels: dict[str, list] = {}
    for r in results:
        levels.setdefault(r["level"], []).append(r)

    metrics_by_level = {}
    for level, level_results in levels.items():
        lt = len(level_results)
        lem = sum(
            1 for r in level_results if r["exact_match"]
        )
        lex = sum(
            1 for r in level_results
            if r["execution_match"]
        )
        lcf = sum(
            float(r.get("component_f1_overall") or 0.0)
            for r in level_results
        )
        lrf = sum(
            float(r.get("row_f1") or 0.0)
            for r in level_results
        )
        metrics_by_level[level] = {
            "exact_match_score": lem / lt,
            "execution_accuracy_score": lex / lt,
            "component_f1_score": lcf / lt,
            "row_f1_score": lrf / lt,
            "total_cases": lt,
        }

    return {
        "exact_match_score": em_count / total,
        "execution_accuracy_score": ex_count / total,
        "component_f1_score": comp_f1_sum / total,
        "row_f1_score": row_f1_sum / total,
        "total_cases": total,
        "metrics_by_level": metrics_by_level,
    }


def build_report(detailed_results: list[dict]) -> dict:
    """Build a full report dict from detailed result dicts.

    Mirrors TextToSQLBenchmark.get_report_data() but
    accepts plain dicts instead of EvaluationResult
    dataclasses.
    """
    by_model: dict[str, list] = {}
    by_agent: dict[str, list] = {}
    by_combo: dict[str, list] = {}

    for r in detailed_results:
        by_model.setdefault(r["model"], []).append(r)
        by_agent.setdefault(r["agent"], []).append(r)
        combo = (
            f"{r['model']}|{r['agent']}"
            f"|{r.get('params_label', '')}"
        )
        by_combo.setdefault(combo, []).append(r)

    return {
        "overall_metrics": _calculate_metrics(
            detailed_results
        ),
        "metrics_by_model": {
            m: _calculate_metrics(rs)
            for m, rs in by_model.items()
        },
        "metrics_by_agent": {
            a: _calculate_metrics(rs)
            for a, rs in by_agent.items()
        },
        "metrics_by_combination": {
            c: _calculate_metrics(rs)
            for c, rs in by_combo.items()
        },
        "detailed_results": detailed_results,
    }


def _result_key(r: dict) -> tuple:
    """Unique identity key for a single result row."""
    return (
        r["test_id"],
        r["model"],
        r["agent"],
        r.get("params_label", ""),
    )


def merge_files(
    input_files: list[str | Path],
    allow_duplicates: bool = False,
) -> dict:
    """Load and merge result files into a single report.

    Args:
        input_files: Paths to benchmark result JSON files.
        allow_duplicates: When False (default), raise
            ValueError if the same (test_id, model, agent,
            params_label) tuple appears in more than one
            file.  Set to True to include duplicate rows
            anyway (e.g. to combine re-runs).

    Returns:
        A report dict in the same format produced by
        TextToSQLBenchmark.get_report_data().

    Raises:
        FileNotFoundError: If any input file is missing.
        ValueError: If duplicates are found and
            allow_duplicates is False.
    """
    all_results: list[dict] = []
    seen: set[tuple] = set()

    for filepath in input_files:
        path = Path(filepath)
        if not path.exists():
            raise FileNotFoundError(
                f"File not found: {filepath}"
            )

        with open(path) as f:
            data = json.load(f)

        rows = data.get("detailed_results", [])

        for r in rows:
            key = _result_key(r)
            if key in seen:
                if not allow_duplicates:
                    raise ValueError(
                        f"Duplicate entry {key} found "
                        f"in {filepath}. Use "
                        "--allow-duplicates to merge "
                        "anyway."
                    )
            else:
                seen.add(key)

            all_results.append(r)

    return build_report(all_results)


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Merge benchmark result JSON files "
            "into a single file."
        ),
    )
    parser.add_argument(
        "files",
        nargs="+",
        help="Input benchmark result JSON files",
    )
    parser.add_argument(
        "-o", "--output",
        required=True,
        help="Output JSON file path",
    )
    parser.add_argument(
        "--allow-duplicates",
        action="store_true",
        help=(
            "Allow merging files that share "
            "(test_id, model, agent, params_label) "
            "combinations"
        ),
    )

    args = parser.parse_args()

    try:
        report = merge_files(
            args.files,
            allow_duplicates=args.allow_duplicates,
        )
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(report, f, indent=2)

    total = report["overall_metrics"]["total_cases"]
    print(
        f"Merged {len(args.files)} file(s) "
        f"({total} results) -> {args.output}"
    )


if __name__ == "__main__":
    main()
