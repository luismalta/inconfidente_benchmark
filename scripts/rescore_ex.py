"""Re-score EX of a saved benchmark run with the current metric.

Re-executes the stored generated/gold SQL against the live DB and applies the
current `check_execution_match` (with each question's `answer_spec`). Used to
back-fill results after the 2026-06-11 fix to the `required_columns` branch
(alias false-negative), without re-running the models.

Usage (from the benchmark repo root, DB up):
    uv run python scripts/rescore_ex.py results/<timestamp> [dataset.json]

Defaults to the dev dataset. Prints old vs corrected EX per model.
"""

import collections
import json
import re
import sys

from text_to_sql_benchmark.db.connection import BenchmarkDBConnection
from text_to_sql_benchmark.evaluation.metrics import check_execution_match

RDIR = sys.argv[1]
DATASET = sys.argv[2] if len(sys.argv) > 2 else "data/benchmark_transparencia_dev.json"

env = {}
for line in open(".env"):
    m = re.match(r'\s*(\w+)\s*=\s*"?([^"\n]*)"?', line)
    if m:
        env[m.group(1)] = m.group(2)

conn = BenchmarkDBConnection(
    user=env["DB_USER"],
    password=env["DB_PASSWORD"],
    host=env["DB_HOST"],
    port=int(env["DB_PORT"]),
    database=env["DB_NAME"],
)

questions = {
    q["id"]: q
    for q in json.load(open(DATASET))["benchmark_questions"]
}
data = json.load(open(RDIR + "/results.json"))

new = collections.defaultdict(lambda: [0, 0])
old = collections.defaultdict(lambda: [0, 0])
for r in data["detailed_results"]:
    q = questions.get(r["test_id"])
    if not q:
        continue
    try:
        gen = conn.execute_query_with_columns(r["generated_sql"])
    except Exception:
        gen = None
    try:
        gold = conn.execute_query_with_columns(q["gold_sql"])
    except Exception:
        gold = None
    ex = bool(
        gen is not None
        and gold is not None
        and check_execution_match(
            gen, gold, q["gold_sql"], answer_spec=q.get("answer_spec")
        )
    )
    m = r["model"]
    new[m][1] += 1
    new[m][0] += int(ex)
    old[m][1] += 1
    old[m][0] += int(r["execution_match"])

print(f"{'modelo':30}{'EX antigo':>11}{'EX corrig.':>12}")
for m in sorted(new, key=lambda x: -new[x][0] / new[x][1]):
    print(
        f"{m.split('/')[-1]:30}"
        f"{100 * old[m][0] / old[m][1]:10.0f}%"
        f"{100 * new[m][0] / new[m][1]:11.0f}%"
    )
