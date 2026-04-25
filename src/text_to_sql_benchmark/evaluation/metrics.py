"""Evaluation metrics for Text-to-SQL benchmark.

Provides Exact Match (EM) and Execution Match (EX).
"""

import ast
import re
from decimal import Decimal
from typing import Optional

import sqlglot
import sqlglot.expressions as exp


def normalize_sql(sql: Optional[str]) -> str:
    """Normalize SQL string for comparison.

    Operations:
    - Convert to lowercase
    - Remove line comments (--)
    - Remove schema prefix (public.)
    - Remove column/table aliases safely via sqlglot
      (avoids CAST false-positive from a plain regex)
    - Remove trailing semicolon
    - Normalize whitespace
    """
    if not sql:
        return ""

    result = sql.strip().rstrip(";")
    result = re.sub(
        r"--.*$", "", result, flags=re.MULTILINE
    )
    result = result.replace("public.", "")

    try:
        tree = sqlglot.parse_one(result)
        for alias_node in tree.find_all(exp.Alias):
            alias_node.replace(alias_node.this)
        result = tree.sql().lower()
    except Exception:
        # Fallback: regex alias removal
        # (may have CAST false-positives)
        result = result.lower()
        result = re.sub(r"\s+as\s+\w+", "", result)

    result = re.sub(r"\s+", " ", result)
    return result.strip()


def _has_order_by(sql: str) -> bool:
    """Return True if the SQL has a top-level ORDER BY."""
    try:
        tree = sqlglot.parse_one(sql.strip().rstrip(";"))
        return tree.args.get("order") is not None
    except Exception:
        return bool(
            re.search(
                r"\border\s+by\b", sql, re.IGNORECASE
            )
        )


def normalize_result(
    result, *, ordered: bool = False
) -> str:
    """Normalize query result for comparison.

    Converts Decimal to float; accepts strings and lists.
    When *ordered* is False (default) results are sorted
    for order-insensitive comparison.  Pass *ordered=True*
    when the gold query contains ORDER BY so that the row
    sequence returned by the database is preserved.
    """
    if result is None:
        return ""

    def convert_value(val):
        if isinstance(val, Decimal):
            return float(val)
        return val

    def convert_row(row):
        if isinstance(row, (list, tuple)):
            return tuple(convert_value(v) for v in row)
        return convert_value(row)

    if isinstance(result, str):
        try:
            parsed = ast.literal_eval(result)
            if isinstance(parsed, list):
                converted = [
                    convert_row(r) for r in parsed
                ]
                return str(
                    converted
                    if ordered
                    else sorted(converted)
                )
        except (ValueError, SyntaxError):
            return result.strip()

    if isinstance(result, list):
        converted = [convert_row(r) for r in result]
        return str(
            converted if ordered else sorted(converted)
        )

    return str(result)


def _sql_components(sql: str) -> Optional[dict]:
    """Parse SQL into clause-level components.

    Returns a dict with frozensets/tuples for each SQL
    clause, suitable for SPIDER-style component matching.
    Returns None when parsing fails or the statement is
    not a SELECT.

    Clause treatment:
    - SELECT, GROUP BY: frozenset (order-insensitive)
    - WHERE: frozenset of top-level AND conditions
    - FROM: frozenset of table names
    - ORDER BY: tuple (order is semantically significant)
    - HAVING, LIMIT: single string
    """
    try:
        tree = sqlglot.parse_one(sql)
    except Exception:
        return None

    if not isinstance(tree, exp.Select):
        return None

    def _expr_sql(node: exp.Expression) -> str:
        return node.sql().lower()

    def _flatten_and(
        node: exp.Expression,
    ) -> list[str]:
        if isinstance(node, exp.And):
            return _flatten_and(
                node.left
            ) + _flatten_and(node.right)
        return [_expr_sql(node)]

    components: dict = {}

    # SELECT: set of expressions with aliases stripped
    if tree.expressions:
        components["select"] = frozenset(
            _expr_sql(
                e.this if isinstance(e, exp.Alias) else e
            )
            for e in tree.expressions
        )

    # FROM + JOINs: set of bare table names
    tables: list[exp.Table] = []
    from_clause = tree.args.get("from")
    if from_clause:
        tables.extend(from_clause.find_all(exp.Table))
    for join in tree.args.get("joins") or []:
        tables.extend(join.find_all(exp.Table))
    if tables:
        components["from"] = frozenset(
            t.name.lower() for t in tables
        )

    # WHERE: set of individual AND-level conditions
    where = tree.args.get("where")
    if where:
        components["where"] = frozenset(
            _flatten_and(where.this)
        )

    # GROUP BY: set of grouping expressions
    group = tree.args.get("group")
    if group:
        components["group_by"] = frozenset(
            _expr_sql(e) for e in group.expressions
        )

    # HAVING: single string
    having = tree.args.get("having")
    if having:
        components["having"] = _expr_sql(having.this)

    # ORDER BY: tuple (row sequence is significant)
    order = tree.args.get("order")
    if order:
        components["order_by"] = tuple(
            _expr_sql(e) for e in order.expressions
        )

    # LIMIT
    limit = tree.args.get("limit")
    if limit:
        components["limit"] = _expr_sql(limit)

    return components


def check_exact_match(
    generated_sql: Optional[str],
    gold_sql: Optional[str],
) -> bool:
    """Check Exact Match (EM) between generated and gold SQL.

    Uses SPIDER-style component matching: SELECT columns,
    WHERE conditions, and GROUP BY expressions are compared
    as sets so that logically equivalent queries with
    reordered clauses are treated as equal.  Falls back to
    normalised string comparison when sqlglot cannot parse
    either query.
    """
    if not generated_sql or not gold_sql:
        return False

    def _preprocess(sql: str) -> str:
        sql = sql.strip().rstrip(";")
        sql = re.sub(
            r"--.*$", "", sql, flags=re.MULTILINE
        )
        return sql.replace("public.", "")

    gen_components = _sql_components(
        _preprocess(generated_sql)
    )
    gold_components = _sql_components(
        _preprocess(gold_sql)
    )

    if (
        gen_components is not None
        and gold_components is not None
    ):
        return gen_components == gold_components

    # Fallback: normalised string comparison
    normalized_gen = normalize_sql(generated_sql)
    normalized_gold = normalize_sql(gold_sql)

    if not normalized_gen or not normalized_gold:
        return False

    return normalized_gen == normalized_gold


def check_execution_match(
    generated_result,
    expected_result,
    gold_sql: Optional[str] = None,
) -> bool:
    """Check Execution Match (EX) between query results.

    When *gold_sql* is provided and contains a top-level
    ORDER BY, results are compared in the order returned by
    the database (order-sensitive).  Otherwise comparison
    is order-insensitive.
    """
    if generated_result is None:
        return False
    if expected_result is None:
        return False

    ordered = _has_order_by(gold_sql) if gold_sql else False

    norm_gen = normalize_result(
        generated_result, ordered=ordered
    )
    norm_exp = normalize_result(
        expected_result, ordered=ordered
    )

    return norm_gen == norm_exp
