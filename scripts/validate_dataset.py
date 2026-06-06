#!/usr/bin/env python3
"""Validate a benchmark JSON dataset against the real database.

Usage:
    uv run python scripts/validate_dataset.py data/benchmark_transparencia_v1.json
"""

import json
import sys
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional

import psycopg2
import sqlglot
import sqlglot.expressions as exp

# ---------------------------------------------------------------------------
# Issue model
# ---------------------------------------------------------------------------


class Severity(str, Enum):
    ERROR = "ERROR"
    WARNING = "WARNING"


@dataclass
class Issue:
    severity: Severity
    question_id: str
    check: str
    detail: str


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------

DB_PARAMS = dict(
    host="localhost",
    port=5432,
    user="admin",
    password="admin",
    dbname="transparencia",
)


def connect():
    return psycopg2.connect(**DB_PARAMS)


def execute_query(conn, sql: str):
    """Return (rows, error_message). rows is None on error."""
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchall()
            return rows, None
    except Exception as exc:
        conn.rollback()
        return None, str(exc)


# ---------------------------------------------------------------------------
# sqlglot helpers
# ---------------------------------------------------------------------------

_CLAUSE_KEYWORD_MAP = {
    exp.Select: "SELECT",
    exp.From: "FROM",
    exp.Where: "WHERE",
    exp.Group: "GROUP BY",
    exp.Order: "ORDER BY",
    exp.Having: "HAVING",
    exp.Join: "JOIN",
    exp.Limit: "LIMIT",
    exp.Distinct: "DISTINCT",
    # aggregate functions
    exp.Sum: "SUM",
    exp.Count: "COUNT",
    exp.Avg: "AVG",
    exp.Max: "MAX",
    exp.Min: "MIN",
    exp.Subquery: "SUBQUERY",
    exp.Union: "UNION",
    exp.Intersect: "INTERSECT",
    exp.Except: "EXCEPT",
}


def extract_clauses(sql: str) -> set[str]:
    """Return a set of SQL keyword labels present in the parsed AST."""
    try:
        tree = sqlglot.parse_one(sql, dialect="postgres")
    except Exception:
        return set()

    found: set[str] = set()
    for node_type, label in _CLAUSE_KEYWORD_MAP.items():
        if tree.find(node_type):
            found.add(label)
    return found


def extract_tables(sql: str) -> set[str]:
    """Return table names referenced in FROM / JOIN clauses."""
    try:
        tree = sqlglot.parse_one(sql, dialect="postgres")
    except Exception:
        return set()

    tables: set[str] = set()
    for tbl in tree.find_all(exp.Table):
        name = tbl.name
        if name:
            tables.add(name.lower())
    return tables


def has_order_by(sql: str) -> bool:
    try:
        tree = sqlglot.parse_one(sql, dialect="postgres")
        return tree.find(exp.Order) is not None
    except Exception:
        return False


def count_order_by_columns(sql: str) -> int:
    """Return number of expressions in ORDER BY."""
    try:
        tree = sqlglot.parse_one(sql, dialect="postgres")
        order = tree.find(exp.Order)
        if order is None:
            return 0
        return len(list(order.find_all(exp.Ordered)))
    except Exception:
        return 0


def has_limit(sql: str) -> bool:
    try:
        tree = sqlglot.parse_one(sql, dialect="postgres")
        return tree.find(exp.Limit) is not None
    except Exception:
        return False


def has_select_star(sql: str) -> bool:
    try:
        tree = sqlglot.parse_one(sql, dialect="postgres")
        for sel in tree.find_all(exp.Star):
            return True
        return False
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Validation logic
# ---------------------------------------------------------------------------


def check_question(
    q,  # BenchmarkQuestion
    conn,
) -> list[Issue]:
    issues: list[Issue] = []
    qid = q.id
    sql = q.gold_sql

    # ------------------------------------------------------------------
    # ERROR: gold_sql fails to execute
    # ------------------------------------------------------------------
    rows, err = execute_query(conn, sql)
    if err is not None:
        issues.append(
            Issue(
                severity=Severity.ERROR,
                question_id=qid,
                check="sql_execution",
                detail=f"Query failed: {err}",
            )
        )
        # Cannot continue if query failed
        return issues

    # ------------------------------------------------------------------
    # ERROR: gold_sql returns 0 rows
    # ------------------------------------------------------------------
    expects_empty = False
    if q.answer_spec is not None:
        # answer_spec has no expects_empty field, check notes
        pass
    if q.notes and "expects_empty" in q.notes.lower():
        expects_empty = True

    if not expects_empty and len(rows) == 0:
        issues.append(
            Issue(
                severity=Severity.ERROR,
                question_id=qid,
                check="empty_result",
                detail="gold_sql returned 0 rows (add expects_empty to notes if intentional)",
            )
        )

    # ------------------------------------------------------------------
    # WARNING: sql_components mismatch
    # ------------------------------------------------------------------
    declared_components = {c.upper() for c in (q.sql_components or [])}
    extracted_components = extract_clauses(sql)

    if declared_components:
        mismatch = declared_components.symmetric_difference(extracted_components)
        # Mismatch ratio based on declared components
        mismatch_ratio = len(mismatch) / max(len(declared_components), 1)
        if mismatch_ratio > 0.20:
            in_declared_not_extracted = declared_components - extracted_components
            in_extracted_not_declared = extracted_components - declared_components
            detail_parts = []
            if in_declared_not_extracted:
                detail_parts.append(
                    f"declared but not found: {sorted(in_declared_not_extracted)}"
                )
            if in_extracted_not_declared:
                detail_parts.append(
                    f"found but not declared: {sorted(in_extracted_not_declared)}"
                )
            issues.append(
                Issue(
                    severity=Severity.WARNING,
                    question_id=qid,
                    check="sql_components_mismatch",
                    detail="; ".join(detail_parts),
                )
            )

    # ------------------------------------------------------------------
    # WARNING: tables mismatch
    # ------------------------------------------------------------------
    declared_tables = {t.lower() for t in (q.tables or [])}
    extracted_tables = extract_tables(sql)

    if declared_tables != extracted_tables:
        in_declared_not_extracted = declared_tables - extracted_tables
        in_extracted_not_declared = extracted_tables - declared_tables
        detail_parts = []
        if in_declared_not_extracted:
            detail_parts.append(
                f"declared but not found: {sorted(in_declared_not_extracted)}"
            )
        if in_extracted_not_declared:
            detail_parts.append(
                f"found but not declared: {sorted(in_extracted_not_declared)}"
            )
        issues.append(
            Issue(
                severity=Severity.WARNING,
                question_id=qid,
                check="tables_mismatch",
                detail="; ".join(detail_parts),
            )
        )

    # ------------------------------------------------------------------
    # WARNING: LIMIT without tiebreaker in ORDER BY
    # ------------------------------------------------------------------
    if has_limit(sql) and has_order_by(sql):
        if count_order_by_columns(sql) < 2:
            issues.append(
                Issue(
                    severity=Severity.WARNING,
                    question_id=qid,
                    check="missing_tiebreaker",
                    detail=(
                        "Query uses LIMIT with ORDER BY on only 1 column — "
                        "results may be non-deterministic without a tiebreaker"
                    ),
                )
            )

    # ------------------------------------------------------------------
    # WARNING: SELECT * without answer_spec.required_columns
    # ------------------------------------------------------------------
    if has_select_star(sql):
        if (
            q.answer_spec is None
            or not q.answer_spec.required_columns
        ):
            issues.append(
                Issue(
                    severity=Severity.WARNING,
                    question_id=qid,
                    check="select_star_no_spec",
                    detail=(
                        "gold_sql uses SELECT * but answer_spec.required_columns "
                        "is absent or empty"
                    ),
                )
            )

    return issues


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main():
    if len(sys.argv) < 2:
        print("Usage: validate_dataset.py <path-to-benchmark.json>", file=sys.stderr)
        sys.exit(2)

    json_path = Path(sys.argv[1])
    if not json_path.exists():
        print(f"File not found: {json_path}", file=sys.stderr)
        sys.exit(2)

    # Import here so the script works when run from project root with uv
    sys.path.insert(
        0,
        str(Path(__file__).resolve().parent.parent / "src"),
    )
    from text_to_sql_benchmark.dataset.schema import BenchmarkDataset

    print(f"Loading dataset: {json_path}")
    raw = json.loads(json_path.read_text())
    try:
        dataset = BenchmarkDataset.model_validate(raw)
    except Exception as exc:
        print(f"[ERROR] Dataset schema validation failed: {exc}", file=sys.stderr)
        sys.exit(1)

    questions = dataset.benchmark_questions
    print(
        f"Parsed {len(questions)} questions — "
        f"connecting to DB {DB_PARAMS['dbname']}@{DB_PARAMS['host']} ...\n"
    )

    try:
        conn = connect()
    except Exception as exc:
        print(f"[ERROR] DB connection failed: {exc}", file=sys.stderr)
        sys.exit(1)

    all_issues: list[Issue] = []

    for q in questions:
        issues = check_question(q, conn)
        all_issues.extend(issues)

    conn.close()

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------
    errors = [i for i in all_issues if i.severity == Severity.ERROR]
    warnings = [i for i in all_issues if i.severity == Severity.WARNING]

    print("=" * 60)
    print("VALIDATION SUMMARY")
    print("=" * 60)
    print(f"  Questions checked : {len(questions)}")
    print(f"  Errors            : {len(errors)}")
    print(f"  Warnings          : {len(warnings)}")
    print()

    if all_issues:
        # Group by severity for display
        for sev in (Severity.ERROR, Severity.WARNING):
            group = [i for i in all_issues if i.severity == sev]
            if not group:
                continue
            print(f"{'─' * 60}")
            print(f"  {sev.value}S ({len(group)})")
            print(f"{'─' * 60}")
            for issue in group:
                print(
                    f"  [{issue.question_id}] {issue.check}\n"
                    f"    → {issue.detail}"
                )
            print()
    else:
        print("  No issues found. Dataset looks clean!")

    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
