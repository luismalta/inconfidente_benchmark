"""Database connection for benchmark query execution."""

import logging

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
        if self.connection is None:
            raise ConnectionError(
                "No database connection available"
            )

        cursor = self.connection.cursor()
        try:
            cursor.execute(sql)
            rows = cursor.fetchall()
            cols = (
                [d[0] for d in cursor.description]
                if cursor.description
                else []
            )
            return cols, rows
        except Exception as e:
            self.connection.rollback()
            raise e
        finally:
            cursor.close()

    def close(self):
        """Close the database connection."""
        if self.connection:
            self.connection.close()
            logger.info("Benchmark DB connection closed")
