#!/usr/bin/env python3
"""Migrate old benchmark result JSON files to the current format.

Old format stored component_f1_overall, component_f1_breakdown, and row_f1
but lacked dataset metadata fields (persona, phrasing_style, sql_features,
tables). This script enriches each result entry with metadata from the
original dataset (looked up by test_id) and drops the obsolete F1 fields.

Usage:
    uv run python scripts/migrate_results.py \\
        results/20260516_223039/results.json \\
        --dataset data/benchmark_transparencia_v1.json

    # Custom output path:
    uv run python scripts/migrate_results.py results/old.json \\
        --dataset data/benchmark_transparencia_v1.json \\
        --output results/old_migrated.json
"""

import argparse
import json
import sys
from pathlib import Path

# Fields that existed in old format but are no longer part of EvaluationResult
_OBSOLETE_FIELDS = {
    "component_f1_overall",
    "component_f1_breakdown",
    "row_f1",
}

# Metadata fields added in the new format (sourced from the dataset)
_METADATA_FIELDS = (
    "persona",
    "phrasing_style",
    "sql_features",
    "tables",
)


def _load_json(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _build_dataset_index(dataset_path: Path) -> dict[str, dict]:
    """Return {test_id: question_dict} from the benchmark dataset JSON."""
    data = _load_json(dataset_path)
    questions = data.get("benchmark_questions", data)
    if isinstance(questions, list):
        return {q["id"]: q for q in questions}
    raise ValueError(
        f"Unexpected dataset format in {dataset_path}. "
        "Expected a list or a dict with 'benchmark_questions' key."
    )


def _migrate_result(
    row: dict,
    index: dict[str, dict],
    *,
    warn_missing: bool = True,
) -> dict:
    """Return a result dict with metadata injected and F1 fields dropped."""
    out = {k: v for k, v in row.items() if k not in _OBSOLETE_FIELDS}

    tid = row.get("test_id", "")
    question = index.get(tid)

    if question is None and warn_missing:
        print(
            f"  [warn] test_id '{tid}' not found in dataset "
            "— metadata fields will be null/empty.",
            file=sys.stderr,
        )

    for field in _METADATA_FIELDS:
        if field not in out:
            default = [] if field in ("sql_features", "tables") else None
            out[field] = question.get(field, default) if question else default

    return out


def _rebuild_metrics(detailed: list[dict]) -> dict:
    """Recompute aggregate metrics from the migrated detailed_results.

    Avoids importing the full benchmark stack — just recalculates the
    numbers that calculate_metrics() produces in the new format.
    """
    if not detailed:
        return {
            "exact_match_score": 0.0,
            "execution_accuracy_score": 0.0,
            "ves_score": 0.0,
            "total_cases": 0,
            "null_count": 0,
            "null_rate": 0.0,
            "metrics_by_level": {},
        }

    total = len(detailed)
    em = sum(1 for r in detailed if r.get("exact_match"))
    ex = sum(1 for r in detailed if r.get("execution_match"))
    null_n = sum(1 for r in detailed if not r.get("generated_sql"))
    ves_sum = sum(r.get("ves", 0.0) for r in detailed)

    level_groups: dict[str, list] = {}
    for r in detailed:
        level_groups.setdefault(r.get("level", "Unknown"), []).append(r)

    _order = {"Easy": 0, "Medium": 1, "Hard": 2}
    metrics_by_level = {}
    for level in sorted(level_groups, key=lambda lv: _order.get(lv, 99)):
        lr = level_groups[level]
        lt = len(lr)
        metrics_by_level[level] = {
            "exact_match_score": (
                sum(1 for r in lr if r.get("exact_match")) / lt
            ),
            "execution_accuracy_score": sum(
                1 for r in lr if r.get("execution_match")
            ) / lt,
            "ves_score": sum(r.get("ves", 0.0) for r in lr) / lt,
            "total_cases": lt,
        }

    return {
        "exact_match_score": em / total,
        "execution_accuracy_score": ex / total,
        "ves_score": ves_sum / total,
        "total_cases": total,
        "null_count": null_n,
        "null_rate": null_n / total,
        "metrics_by_level": metrics_by_level,
    }


def _rebuild_by_key(
    detailed: list[dict], key: str
) -> dict[str, dict]:
    groups: dict[str, list] = {}
    for r in detailed:
        groups.setdefault(r.get(key, "unknown"), []).append(r)
    return {k: _rebuild_metrics(v) for k, v in groups.items()}


def migrate(
    input_path: Path,
    dataset_path: Path,
    output_path: Path,
) -> None:
    print(f"Loading results:  {input_path}")
    report = _load_json(input_path)

    print(f"Loading dataset:  {dataset_path}")
    index = _build_dataset_index(dataset_path)
    print(f"  {len(index)} questions indexed.")

    raw = report.get("detailed_results", [])
    print(f"Migrating {len(raw)} result entries...")

    migrated = [_migrate_result(row, index) for row in raw]

    # Rebuild the full report structure with new metrics (no F1)
    overall = _rebuild_metrics(migrated)

    by_model = _rebuild_by_key(migrated, "model")
    by_agent = _rebuild_by_key(migrated, "agent")

    combo_groups: dict[str, list] = {}
    for r in migrated:
        key = f"{r.get('model')}|{r.get('agent')}|{r.get('params_label')}"
        combo_groups.setdefault(key, []).append(r)
    by_combo = {k: _rebuild_metrics(v) for k, v in combo_groups.items()}

    new_report = {
        **{
            k: v
            for k, v in report.items()
            if k
            not in (
                "overall_metrics",
                "overall_metrics_filtered",
                "metrics_by_model",
                "metrics_by_model_filtered",
                "metrics_by_agent",
                "metrics_by_agent_filtered",
                "metrics_by_combination",
                "detailed_results",
            )
        },
        "overall_metrics": overall,
        "overall_metrics_filtered": overall,
        "metrics_by_model": by_model,
        "metrics_by_model_filtered": by_model,
        "metrics_by_agent": by_agent,
        "metrics_by_agent_filtered": by_agent,
        "metrics_by_combination": by_combo,
        "detailed_results": migrated,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(new_report, f, ensure_ascii=False, indent=2, default=str)

    print(f"Saved migrated results to: {output_path}")

    # Quick summary
    meta_hit = sum(
        1 for r in migrated if r.get("persona") is not None
    )
    print(
        f"Metadata coverage: {meta_hit}/{len(migrated)} results "
        f"enriched with persona/phrasing_style/sql_features/tables."
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Migrate old benchmark results to the current format."
    )
    parser.add_argument(
        "input",
        metavar="RESULTS_JSON",
        help="Path to the old results.json file.",
    )
    parser.add_argument(
        "--dataset",
        required=True,
        metavar="DATASET_JSON",
        help="Path to the benchmark dataset JSON used to enrich metadata.",
    )
    parser.add_argument(
        "--output",
        metavar="OUTPUT_JSON",
        help=(
            "Output path. Defaults to <input_stem>_migrated.json "
            "in the same directory as the input file."
        ),
    )
    args = parser.parse_args()

    input_path = Path(args.input)
    dataset_path = Path(args.dataset)

    if not input_path.exists():
        print(f"Error: results file not found: {input_path}", file=sys.stderr)
        sys.exit(1)
    if not dataset_path.exists():
        print(
            f"Error: dataset file not found: {dataset_path}",
            file=sys.stderr,
        )
        sys.exit(1)

    if args.output:
        output_path = Path(args.output)
    else:
        output_path = input_path.with_stem(input_path.stem + "_migrated")

    migrate(input_path, dataset_path, output_path)


if __name__ == "__main__":
    main()
