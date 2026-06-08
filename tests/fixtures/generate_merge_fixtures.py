"""Generate the synthetic result fixtures used by test_merge_results.

These replace the old, gitignored real run files (which were lost and
in a now-obsolete flat format). The fixtures are committed golden
snapshots: each is a full report built from a small, curated set of
detailed_results via ``build_report`` — so re-running ``merge_files``
on a fixture reproduces its stored metrics exactly.

Invariants the tests rely on:
- A, B and C use disjoint ``model|agent|params`` combinations, so a
  merge never blends rows from different files into the same cell.
- Each file's rows have unique (test_id, model, agent, params_label)
  keys; the same key only collides when a file is merged with itself.
- A spread of levels and EM/EX truth values keeps the metrics
  non-trivial.

Regenerate after an intentional change to ``build_report`` output:

    uv run python tests/fixtures/generate_merge_fixtures.py
"""

import json
from pathlib import Path

from text_to_sql_benchmark.tools.merge import build_report


def _row(test_id, model, agent, level, em, ex, params="default"):
    return {
        "test_id": test_id,
        "model": model,
        "agent": agent,
        "params_label": params,
        "level": level,
        "exact_match": em,
        "execution_match": ex,
    }


# File A — two models under one agent, all three levels.
ROWS_A = [
    _row("E1", "model-a1", "Din", "Easy", True, True),
    _row("M1", "model-a1", "Din", "Medium", False, True),
    _row("H1", "model-a1", "Din", "Hard", False, False),
    _row("E2", "model-a2", "Din", "Easy", True, True),
    _row("M2", "model-a2", "Din", "Medium", False, False),
]

# File B — a different model and agent (disjoint combos from A).
ROWS_B = [
    _row("E1", "model-b1", "ReactAgent", "Easy", True, True),
    _row("M1", "model-b1", "ReactAgent", "Medium", True, False),
    _row("H1", "model-b1", "ReactAgent", "Hard", False, False),
]

# File C — yet another model (disjoint combos from A and B).
ROWS_C = [
    _row("E1", "model-c1", "Din", "Easy", True, True),
    _row("H1", "model-c1", "Din", "Hard", False, True),
]


def main():
    here = Path(__file__).parent
    for name, rows in [
        ("merge_a.json", ROWS_A),
        ("merge_b.json", ROWS_B),
        ("merge_c.json", ROWS_C),
    ]:
        report = build_report(rows)
        (here / name).write_text(json.dumps(report, indent=2) + "\n")
        print(f"wrote {name} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
