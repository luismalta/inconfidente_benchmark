"""Opt-in smoke test against the real ``inconfidente_llm`` DB.

Skipped by default. Enable with ``pytest -m integration``; if the
.env credentials are missing or the DB is unreachable, the test
also skips gracefully.
"""

import os
from pathlib import Path

import pytest

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def real_db():
    from text_to_sql_benchmark.db.connection import (
        BenchmarkDBConnection,
    )

    env_path = Path(__file__).parent.parent / ".env"
    if env_path.exists():
        from dotenv import load_dotenv

        load_dotenv(env_path)

    required = (
        "DB_USER",
        "DB_PASSWORD",
        "DB_HOST",
        "DB_PORT",
        "DB_NAME",
    )
    missing = [k for k in required if not os.getenv(k)]
    if missing:
        pytest.skip(f"missing env vars: {missing}")

    db = BenchmarkDBConnection(
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        host=os.environ["DB_HOST"],
        port=os.environ["DB_PORT"],
        database=os.environ["DB_NAME"],
    )
    if db.connection is None:
        pytest.skip("DB not reachable")
    yield db
    db.close()


def test_select_one(real_db):
    cols, rows = real_db.execute_query_with_columns("SELECT 1 AS one")
    assert cols == ["one"]
    assert rows == [(1,)]


def test_timed_query(real_db):
    cols, rows, elapsed = real_db.execute_query_timed(
        "SELECT 1 AS v", repeats=3
    )
    assert rows == [(1,)]
    assert elapsed >= 0.0
