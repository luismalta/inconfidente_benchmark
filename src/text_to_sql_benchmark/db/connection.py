"""Database connection for benchmark query execution."""

import logging
from typing import Optional

import psycopg2

logger = logging.getLogger(__name__)


class BenchmarkDBConnection:
    """PostgreSQL connection for executing gold and
    generated SQL within benchmark evaluation."""

    def __init__(
        self,
        user: str,
        password: str,
        host: str,
        port: str,
        database: str,
    ):
        self.user = user
        self.password = password
        self.host = host
        self.port = port
        self.database = database
        self.connection = None
        self._connect()

    def _connect(self):
        try:
            self.connection = psycopg2.connect(
                user=self.user,
                password=self.password,
                host=self.host,
                port=self.port,
                database=self.database,
            )
            logger.info(
                "Benchmark DB connected to %s",
                self.database,
            )
        except Exception as e:
            logger.error(
                "Failed to connect to DB: %s", e
            )
            self.connection = None

    def execute_query(self, sql: str) -> list:
        """Execute a read-only SQL query.

        Returns:
            List of tuples (rows).

        Raises:
            ConnectionError: If no DB connection.
            Exception: If query fails.
        """
        if self.connection is None:
            raise ConnectionError(
                "No database connection available"
            )

        cursor = self.connection.cursor()
        try:
            cursor.execute(sql)
            return cursor.fetchall()
        except Exception as e:
            self.connection.rollback()
            raise e
        finally:
            cursor.close()

    def execute_query_with_columns(
        self, sql: str
    ) -> tuple[list[str], list]:
        """Execute SQL and return both column names and rows.

        Column names come from cursor.description and are needed
        by the comparator when answer_spec.required_columns is
        set, so projection can happen by name instead of position.
        """
        cols, rows, _ = self.execute_query_timed(
            sql, repeats=1
        )
        return cols, rows

    def execute_query_timed(
        self, sql: str, repeats: int = 1
    ) -> tuple[list[str], list, float]:
        """Execute ``sql`` ``repeats`` times and return
        ``(cols, rows, median_seconds)``.

        ``rows``/``cols`` come from the last successful
        execution.  Used by VES (BIRD-style efficiency score) —
        ``repeats=1`` gives the legacy single-shot behavior.
        """
        if self.connection is None:
            raise ConnectionError(
                "No database connection available"
            )

        import statistics
        import time

        if repeats < 1:
            repeats = 1

        rows: list = []
        cols: list[str] = []
        times: list[float] = []
        last_exc: Optional[Exception] = None
        for _ in range(repeats):
            cursor = self.connection.cursor()
            try:
                t0 = time.perf_counter()
                cursor.execute(sql)
                fetched = cursor.fetchall()
                t1 = time.perf_counter()
                rows = fetched
                cols = (
                    [
                        d[0]
                        for d in cursor.description
                    ]
                    if cursor.description
                    else []
                )
                times.append(t1 - t0)
            except Exception as e:
                self.connection.rollback()
                last_exc = e
                break
            finally:
                cursor.close()

        if last_exc is not None:
            raise last_exc
        median = (
            statistics.median(times) if times else 0.0
        )
        return cols, rows, median

    def close(self):
        """Close the database connection."""
        if self.connection:
            self.connection.close()
            logger.info("Benchmark DB connection closed")
