"""Evaluation metrics for Text-to-SQL benchmark.

Provides Exact Match (EM) and Execution Match (EX).
"""

import ast
import re
from decimal import Decimal
from typing import Optional


def normalize_sql(sql: Optional[str]) -> str:
    """Normalize SQL string for comparison.

    Operations:
    - Convert to lowercase
    - Remove line comments (--)
    - Remove schema prefix (public.)
    - Remove column aliases (AS ...)
    - Remove trailing semicolon
    - Normalize whitespace
    """
    if not sql:
        return ""

    result = sql.lower()
    result = re.sub(
        r"--.*$", "", result, flags=re.MULTILINE
    )
    result = result.replace("public.", "")
    result = re.sub(r"\s+as\s+\w+", "", result)
    result = result.rstrip(";")
    result = re.sub(r"\s+", " ", result)

    return result.strip()


def normalize_result(result) -> str:
    """Normalize query result for comparison.

    Converts Decimal to float, accepts strings and
    lists, sorts results for order-insensitive
    comparison.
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
                return str(sorted(converted))
        except (ValueError, SyntaxError):
            return result.strip()

    if isinstance(result, list):
        converted = [convert_row(r) for r in result]
        return str(sorted(converted))

    return str(result)


def check_exact_match(
    generated_sql: Optional[str],
    gold_sql: Optional[str],
) -> bool:
    """Check Exact Match (EM) between generated and
    gold SQL after normalization."""
    if not generated_sql or not gold_sql:
        return False

    normalized_gen = normalize_sql(generated_sql)
    normalized_gold = normalize_sql(gold_sql)

    if not normalized_gen or not normalized_gold:
        return False

    return normalized_gen == normalized_gold


def check_execution_match(
    generated_result,
    expected_result,
) -> bool:
    """Check Execution Match (EX) between query
    results. Order-insensitive comparison."""
    if generated_result is None:
        return False
    if expected_result is None:
        return False

    norm_gen = normalize_result(generated_result)
    norm_exp = normalize_result(expected_result)

    return norm_gen == norm_exp
