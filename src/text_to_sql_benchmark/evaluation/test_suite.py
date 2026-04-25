"""Test Suite Accuracy (Zhong et al., EMNLP 2020).

Each benchmark question can carry a ``test_suite`` of self-
contained SQLite fixtures.  A query is *test-suite correct* iff
its result matches the gold result on **every** fixture: this
exposes "right by accident on the production DB" failures that
plain Execution Match cannot catch.
"""

from __future__ import annotations

import logging
import sqlite3
from typing import Optional

import sqlglot

logger = logging.getLogger(__name__)


def _transpile_to_sqlite(sql: str) -> Optional[str]:
    """Return ``sql`` rewritten for SQLite, or None on failure.

    The benchmark is curated for PostgreSQL but fixtures run on
    SQLite for speed and isolation.  Any feature sqlglot cannot
    translate (e.g. window functions in older SQLite, EXTRACT
    fields it doesn't recognise) means the question is skipped
    and ``test_suite_match`` reports ``None``.
    """
    try:
        return sqlglot.transpile(
            sql, read="postgres", write="sqlite"
        )[0]
    except Exception as e:
        logger.debug(
            "transpile(postgres->sqlite) failed: %s "
            "| sql=%.200s", e, sql,
        )
        return None


def execute_test_suite(
    gold_sql: str,
    generated_sql: Optional[str],
    fixtures: list[dict],
) -> tuple[Optional[bool], list[bool]]:
    """Run gold and generated queries against each fixture.

    Returns ``(all_pass, per_fixture)``:
    - ``all_pass`` is ``None`` when there are no fixtures, or when
      either gold or generated cannot be transpiled to SQLite.
    - Otherwise it is the AND of the per-fixture results.
    """
    if not fixtures:
        return None, []

    gold_sqlite = _transpile_to_sqlite(gold_sql)
    if gold_sqlite is None:
        return None, []

    if not generated_sql:
        return False, [False] * len(fixtures)
    gen_sqlite = _transpile_to_sqlite(generated_sql)
    if gen_sqlite is None:
        return False, [False] * len(fixtures)

    per_fixture: list[bool] = []
    for fixture in fixtures:
        with sqlite3.connect(":memory:") as conn:
            try:
                for stmt in fixture["setup_sql"]:
                    conn.executescript(stmt)
                gold_rows = list(
                    conn.execute(gold_sqlite).fetchall()
                )
            except Exception as e:
                logger.warning(
                    "Test suite fixture %s gold setup "
                    "failed: %s",
                    fixture.get("name", "?"), e,
                )
                per_fixture.append(False)
                continue

            try:
                gen_rows = list(
                    conn.execute(gen_sqlite).fetchall()
                )
            except Exception as e:
                logger.debug(
                    "generated query failed on fixture "
                    "%s: %s",
                    fixture.get("name", "?"), e,
                )
                per_fixture.append(False)
                continue

            per_fixture.append(
                _rows_match(gold_rows, gen_rows)
            )

    return all(per_fixture), per_fixture


def _rows_match(
    gold: list[tuple], gen: list[tuple]
) -> bool:
    """Multiset comparison without row ordering."""
    if len(gold) != len(gen):
        return False
    return sorted(map(tuple, gold), key=repr) == sorted(
        map(tuple, gen), key=repr
    )
