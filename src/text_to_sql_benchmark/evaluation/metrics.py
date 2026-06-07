"""Evaluation metrics for Text-to-SQL benchmark.

Provides:
- Exact Match (EM) via SPIDER-style component matching
- Execution Match (EX) with optional answer_spec contract
- Component F1 (per-clause partial credit, diagnostic)
- Row F1 (multiset partial credit on result rows)

Threats T1-T4 from the plan are mitigated here:
- T1: parse failures from sqlglot are counted and logged.
- T2: ``_sql_components`` strips column aliases AND redundant
      single-table column qualifiers before extracting clauses.
- T3: int / float / Decimal collapse to a canonical float and
      are rounded to ``NUMERIC_PRECISION`` decimal places.
- T4: string values are stripped and Unicode-normalised to NFC.
"""

import ast
import logging
import math
import re
import unicodedata
from collections import Counter
from decimal import Decimal
from typing import Optional

import sqlglot
import sqlglot.expressions as exp

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Parse-failure instrumentation (T1)
# ---------------------------------------------------------------------------

_PARSE_FAILURE_COUNTS: dict[str, int] = {
    "normalize_sql": 0,
    "sql_components": 0,
    "has_order_by": 0,
}


def _record_parse_failure(
    origin: str, sql: Optional[str], exc: Exception
) -> None:
    """Increment the per-origin failure counter and log a warning.

    ``origin`` is one of the known keys in ``_PARSE_FAILURE_COUNTS``.
    Unknown origins still count under their own key so nothing is
    silently dropped.
    """
    _PARSE_FAILURE_COUNTS[origin] = _PARSE_FAILURE_COUNTS.get(origin, 0) + 1
    snippet = (sql or "").strip()[:200]
    logger.warning(
        "sqlglot parse failed in %s: %s | sql=%s",
        origin,
        exc,
        snippet,
    )


def get_parse_failure_stats() -> dict[str, int]:
    """Return a copy of the parse-failure counters."""
    return dict(_PARSE_FAILURE_COUNTS)


def reset_parse_failure_stats() -> None:
    """Reset all counters to zero (used by tests and runners)."""
    for key in _PARSE_FAILURE_COUNTS:
        _PARSE_FAILURE_COUNTS[key] = 0


# ---------------------------------------------------------------------------
# Value canonicalisation (T3, T4)
# ---------------------------------------------------------------------------

NUMERIC_PRECISION = 6


def _canonicalize(val):
    """Collapse int/float/Decimal to a rounded float and normalise
    string whitespace + Unicode form. None and bool pass through."""
    if val is None:
        return None
    if isinstance(val, bool):
        return val
    if isinstance(val, Decimal):
        val = float(val)
    if isinstance(val, (int, float)):
        return round(float(val), NUMERIC_PRECISION)
    if isinstance(val, str):
        return unicodedata.normalize("NFC", val.strip())
    return val


def _canonicalize_row(row):
    if isinstance(row, (list, tuple)):
        return tuple(_canonicalize(v) for v in row)
    return _canonicalize(row)


# ---------------------------------------------------------------------------
# SQL normalisation
# ---------------------------------------------------------------------------


def normalize_sql(sql: Optional[str]) -> str:
    """Normalise SQL string for comparison.

    Operations:
    - Lowercase.
    - Drop line comments and ``public.`` schema prefix.
    - Strip column/table aliases via sqlglot (so ``CAST(x AS INT)``
      isn't mangled like a regex would do).
    - Strip trailing semicolon and collapse whitespace.
    """
    if not sql:
        return ""

    result = sql.strip().rstrip(";")
    result = re.sub(r"--.*$", "", result, flags=re.MULTILINE)
    result = result.replace("public.", "")

    try:
        tree = sqlglot.parse_one(result)
        for alias_node in tree.find_all(exp.Alias):
            # Skip subquery aliases (FROM (SELECT ...) AS sub) — stripping
            # them breaks outer-query references like sub.col
            if not isinstance(alias_node.this, exp.Subquery):
                alias_node.replace(alias_node.this)
        result = tree.sql().lower()
    except Exception as e:
        _record_parse_failure("normalize_sql", result, e)
        result = result.lower()
        result = re.sub(r"\s+as\s+\w+", "", result)

    result = re.sub(r"\s+", " ", result)
    return result.strip()


def _has_order_by(sql: str) -> bool:
    """True if the SQL has a top-level ORDER BY."""
    try:
        tree = sqlglot.parse_one(sql.strip().rstrip(";"))
        return tree.args.get("order") is not None
    except Exception as e:
        _record_parse_failure("has_order_by", sql, e)
        return bool(re.search(r"\border\s+by\b", sql, re.IGNORECASE))


# ---------------------------------------------------------------------------
# Result normalisation
# ---------------------------------------------------------------------------


def normalize_result(result, *, ordered: bool = False) -> str:
    """Normalise a query result for string comparison.

    Each cell is canonicalised (T3, T4): Decimal/int/float collapse
    to a 6-decimal-place float, strings are stripped + NFC.  When
    ``ordered`` is False rows are sorted; otherwise the database
    order is preserved.
    """
    if result is None:
        return ""

    if isinstance(result, str):
        try:
            parsed = ast.literal_eval(result)
        except (ValueError, SyntaxError):
            return result.strip()
        if isinstance(parsed, list):
            return _stringify_rows(parsed, ordered)
        return str(_canonicalize(parsed))

    if isinstance(result, list):
        return _stringify_rows(result, ordered)

    return str(_canonicalize(result))


def _stringify_rows(rows: list, ordered: bool) -> str:
    converted = [_canonicalize_row(r) for r in rows]
    # key=repr avoids TypeError when rows contain None alongside
    # non-None values (Python cannot compare None < int/str)
    return str(converted if ordered else sorted(converted, key=repr))


# ---------------------------------------------------------------------------
# Component extraction (T2)
# ---------------------------------------------------------------------------


def _from_tables(tree: exp.Expression) -> list[exp.Table]:
    """Top-level FROM + JOIN tables, abstracting over the
    ``from`` vs ``from_`` arg-name change between sqlglot
    versions."""
    tables: list[exp.Table] = []
    from_clause = tree.args.get("from_") or tree.args.get("from")
    if from_clause is not None:
        tables.extend(from_clause.find_all(exp.Table))
    for join in tree.args.get("joins") or []:
        tables.extend(join.find_all(exp.Table))
    return tables


def _strip_redundant_table_qualifiers(
    tree: exp.Expression,
) -> exp.Expression:
    """Drop ``t.col`` qualifiers when the query has a single source
    table — generated SQL often qualifies columns even when the
    gold doesn't, and that should not break component matching.
    With more than one table, qualifiers are kept (they're load-
    bearing for joins)."""
    tables = _from_tables(tree)
    if len(tables) <= 1:
        for col in tree.find_all(exp.Column):
            if col.args.get("table"):
                col.set("table", None)
    return tree


def _sql_components(sql: str) -> Optional[dict]:
    """Parse a SELECT into clause-level components.

    Returns a dict with frozensets/tuples per clause, suitable for
    SPIDER-style component matching, or None when parsing fails or
    the statement is not a SELECT.
    """
    try:
        tree = sqlglot.parse_one(sql)
    except Exception as e:
        _record_parse_failure("sql_components", sql, e)
        return None

    if not isinstance(tree, exp.Select):
        return None

    # Strip aliases (T2): column aliases inside SELECT, and table
    # aliases when the query has a single source table.
    for alias_node in tree.find_all(exp.Alias):
        # Skip subquery aliases — removing them corrupts outer references
        if not isinstance(alias_node.this, exp.Subquery):
            alias_node.replace(alias_node.this)
    tree = _strip_redundant_table_qualifiers(tree)

    def _expr_sql(node: exp.Expression) -> str:
        return node.sql().lower()

    def _flatten_or(node: exp.Expression) -> list[str]:
        if isinstance(node, exp.Or):
            return _flatten_or(node.left) + _flatten_or(node.right)
        return [_expr_sql(node)]

    def _normalize_bool_expr(node: exp.Expression) -> str:
        """Normalize a boolean expression, sorting OR operands so that
        ``a OR b`` and ``b OR a`` produce the same canonical string."""
        if isinstance(node, exp.Or):
            parts = _flatten_or(node)
            return "OR(" + ",".join(sorted(parts)) + ")"
        return _expr_sql(node)

    def _flatten_and(
        node: exp.Expression,
    ) -> list[str]:
        if isinstance(node, exp.And):
            return _flatten_and(node.left) + _flatten_and(node.right)
        return [_normalize_bool_expr(node)]

    components: dict = {}

    if tree.expressions:
        components["select"] = frozenset(
            _expr_sql(e) for e in tree.expressions
        )

    tables = _from_tables(tree)
    if tables:
        components["from"] = frozenset(t.name.lower() for t in tables)

    where = tree.args.get("where")
    if where:
        components["where"] = frozenset(_flatten_and(where.this))

    group = tree.args.get("group")
    if group:
        components["group_by"] = frozenset(
            _expr_sql(e) for e in group.expressions
        )

    having = tree.args.get("having")
    if having:
        components["having"] = _expr_sql(having.this)

    order = tree.args.get("order")
    if order:
        components["order_by"] = tuple(_expr_sql(e) for e in order.expressions)

    limit = tree.args.get("limit")
    if limit:
        components["limit"] = _expr_sql(limit)

    return components


# ---------------------------------------------------------------------------
# Exact Match
# ---------------------------------------------------------------------------


def check_exact_match(
    generated_sql: Optional[str],
    gold_sql: Optional[str],
) -> bool:
    """SPIDER-style component match between two SQLs.

    EM is treated as a diagnostic metric: false negatives are
    structural (frozensets do not capture all semantic equivalences
    such as subquery vs CTE, JOIN vs FROM+WHERE) and EM should not
    be used in isolation for ranking.
    """
    if not generated_sql or not gold_sql:
        return False

    def _preprocess(sql: str) -> str:
        sql = sql.strip().rstrip(";")
        sql = re.sub(r"--.*$", "", sql, flags=re.MULTILINE)
        return sql.replace("public.", "")

    gen_components = _sql_components(_preprocess(generated_sql))
    gold_components = _sql_components(_preprocess(gold_sql))

    if gen_components is not None and gold_components is not None:
        return gen_components == gold_components

    normalized_gen = normalize_sql(generated_sql)
    normalized_gold = normalize_sql(gold_sql)

    if not normalized_gen or not normalized_gold:
        return False

    return normalized_gen == normalized_gold


# ---------------------------------------------------------------------------
# answer_spec helpers (3a)
# ---------------------------------------------------------------------------


def _is_cols_rows(value) -> bool:
    """Detect a (cols, rows) tuple emitted by execute_query_with_columns."""
    return (
        isinstance(value, tuple)
        and len(value) == 2
        and isinstance(value[0], list)
        and all(isinstance(c, str) for c in value[0])
        and isinstance(value[1], list)
    )


def _project_columns(
    cols: list[str],
    rows: list,
    keep: list[str],
) -> tuple[list[str], list[tuple]]:
    """Return (kept_cols, rows) projected to ``keep`` order.

    Missing columns are dropped from ``keep`` silently — the caller
    is responsible for deciding whether that is an error.  Column
    matching is case-insensitive.
    """
    lower = [c.lower() for c in cols]
    indices = [
        lower.index(name.lower()) for name in keep if name.lower() in lower
    ]
    kept_cols = [cols[i] for i in indices]
    projected = [tuple(row[i] for i in indices) for row in rows]
    return kept_cols, projected


def _values_within_tolerance(a, b, tol: float) -> bool:
    """True when ``a`` and ``b`` are equal under numeric tolerance.

    Strings/Bool/None require exact equality; numerics use the
    standard relative+absolute tolerance from :func:`math.isclose`.
    """
    if a is None or b is None:
        return a is b
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(
            float(a),
            float(b),
            rel_tol=tol,
            abs_tol=tol,
        )
    return a == b


def _rows_equal_with_tolerance(
    rows_a: list[tuple],
    rows_b: list[tuple],
    tol: float,
    ordered: bool,
) -> bool:
    if len(rows_a) != len(rows_b):
        return False

    if not ordered:
        rows_a = sorted(rows_a, key=repr)
        rows_b = sorted(rows_b, key=repr)

    for ra, rb in zip(rows_a, rows_b):
        if len(ra) != len(rb):
            return False
        for va, vb in zip(ra, rb):
            if not _values_within_tolerance(va, vb, tol):
                return False
    return True


# ---------------------------------------------------------------------------
# Execution Match (3a)
# ---------------------------------------------------------------------------


def _project_to_gold_columns(
    gen_cols: list[str],
    gen_rows: list,
    gold_cols: list[str],
) -> Optional[list[tuple]]:
    """Project ``gen_rows`` onto the gold's output columns, matched by
    name (case-insensitive).

    Neutralises the common projection artifact where the generated query
    returns extra columns (``SELECT *``) or the same columns in a
    different order: only the gold's columns are compared, by name.
    Returns ``None`` (caller falls back to positional comparison) when
    any gold column is absent from the generated result — e.g. when the
    generated query renamed an aggregate so the names no longer line up.
    """
    gen_lower = [c.lower() for c in gen_cols]
    indices: list[int] = []
    for gc in gold_cols:
        gcl = gc.lower()
        if gcl not in gen_lower:
            return None
        indices.append(gen_lower.index(gcl))
    return [tuple(row[i] for i in indices) for row in gen_rows]


def _primary_order_key(
    gold_sql: Optional[str],
    gold_cols: Optional[list[str]],
) -> Optional[tuple[int, bool]]:
    """Resolve the gold's primary ORDER BY key to an output column.

    Returns ``(column_index, is_desc)`` when the first ORDER BY
    expression maps to one of the gold's output columns (by alias/name
    or 1-based ordinal), else ``None``.
    """
    if not gold_sql or not gold_cols:
        return None
    try:
        tree = sqlglot.parse_one(gold_sql)
    except Exception:
        return None
    order = tree.args.get("order")
    if not order or not order.expressions:
        return None
    first = order.expressions[0]
    desc = bool(first.args.get("desc"))
    col_expr = first.this
    lower_cols = [c.lower() for c in gold_cols]

    if isinstance(col_expr, exp.Literal) and col_expr.is_int:
        idx = int(col_expr.name) - 1
        if 0 <= idx < len(gold_cols):
            return (idx, desc)
        return None

    name = getattr(col_expr, "name", None)
    if name and name.lower() in lower_cols:
        return (lower_cols.index(name.lower()), desc)
    return None


def _monotonic(rows: list, idx: int, desc: bool) -> bool:
    """True if column ``idx`` of ``rows`` is sorted (desc/asc).

    NULLs and non-comparable pairs are skipped rather than failing, so a
    correct ranking is not rejected over NULLS-ordering or type quirks.
    """
    vals = [_canonicalize(r[idx]) for r in rows if idx < len(r)]
    for a, b in zip(vals, vals[1:]):
        if a is None or b is None:
            continue
        try:
            if desc and a < b:
                return False
            if not desc and a > b:
                return False
        except TypeError:
            continue
    return True


def _ordering_consistent(
    gen_rows: list,
    exp_rows: list,
    gold_sql: Optional[str],
    gold_cols: Optional[list[str]],
) -> bool:
    """Accept an ordered result whose rows match the gold as a multiset
    and whose primary ORDER BY key is correctly sorted — i.e. the only
    difference is the order of rows tied on that key."""
    key = _primary_order_key(gold_sql, gold_cols)
    if key is None:
        return False
    idx, desc = key
    return _monotonic(gen_rows, idx, desc) and _monotonic(exp_rows, idx, desc)


def _results_match(
    gen_rows: list,
    exp_rows: list,
    ordered: bool,
    tolerance: float,
    gold_sql: Optional[str],
    gold_cols: Optional[list[str]],
) -> bool:
    """Compare two row lists with optional numeric tolerance and
    tie-tolerant ordering."""
    if tolerance > 0:
        canon_gen = [_canonicalize_row(r) for r in gen_rows]
        canon_exp = [_canonicalize_row(r) for r in exp_rows]
        if _rows_equal_with_tolerance(
            canon_gen, canon_exp, tolerance, ordered
        ):
            return True
        if ordered and _rows_equal_with_tolerance(
            canon_gen, canon_exp, tolerance, False
        ):
            return _ordering_consistent(
                gen_rows, exp_rows, gold_sql, gold_cols
            )
        return False

    if normalize_result(gen_rows, ordered=ordered) == normalize_result(
        exp_rows, ordered=ordered
    ):
        return True
    if ordered and normalize_result(
        gen_rows, ordered=False
    ) == normalize_result(exp_rows, ordered=False):
        return _ordering_consistent(gen_rows, exp_rows, gold_sql, gold_cols)
    return False


def check_execution_match(
    generated_result,
    expected_result,
    gold_sql: Optional[str] = None,
    answer_spec: Optional[dict] = None,
) -> bool:
    """Compare two query results.

    Accepts either:
    - the legacy string / list-of-tuples form, or
    - a ``(cols, rows)`` tuple from
      :meth:`BenchmarkDBConnection.execute_query_with_columns`.

    When column names are available, the generated result is projected
    onto the gold's output columns by name, so extra/reordered columns
    (e.g. ``SELECT *``) do not break the match. Ordered comparisons
    accept rows tied on the gold's primary ORDER BY key in a different
    order (gold queries often add non-deterministic tie-breakers).

    When ``answer_spec`` is provided:
    - ``required_columns`` projects both result sets to those
      columns, so generated SQL with extra columns can still match.
    - ``numeric_tolerance`` switches the per-cell comparison to
      :func:`math.isclose`.
    - ``row_order`` overrides the gold-SQL-based ORDER BY heuristic.
    """
    if generated_result is None or expected_result is None:
        return False

    spec = answer_spec or {}
    required = list(spec.get("required_columns") or [])
    tolerance = float(spec.get("numeric_tolerance") or 0.0)
    explicit_order = spec.get("row_order")

    if explicit_order == "ordered":
        ordered = True
    elif explicit_order == "irrelevant":
        ordered = False
    else:
        ordered = _has_order_by(gold_sql) if gold_sql else False

    gen_rows, gen_cols = _coerce_rows(generated_result)
    exp_rows, exp_cols = _coerce_rows(expected_result)

    if required and gen_cols and exp_cols:
        missing_gen = [
            c
            for c in required
            if c.lower() not in [g.lower() for g in gen_cols]
        ]
        missing_exp = [
            c
            for c in required
            if c.lower() not in [g.lower() for g in exp_cols]
        ]
        if missing_gen or missing_exp:
            return False
        _, gen_rows = _project_columns(gen_cols, gen_rows, required)
        _, exp_rows = _project_columns(exp_cols, exp_rows, required)
        gold_cols = required
    elif (
        gen_cols
        and exp_cols
        and gen_rows is not None
        and exp_rows is not None
    ):
        aligned = _project_to_gold_columns(gen_cols, gen_rows, exp_cols)
        if aligned is not None:
            gen_rows = aligned
        gold_cols = exp_cols
    else:
        gold_cols = exp_cols

    if gen_rows is None or exp_rows is None:
        norm_gen = normalize_result(generated_result, ordered=ordered)
        norm_exp = normalize_result(expected_result, ordered=ordered)
        return norm_gen == norm_exp

    return _results_match(
        gen_rows, exp_rows, ordered, tolerance, gold_sql, gold_cols
    )


def _coerce_rows(value):
    """Return ``(rows, cols)`` for a value that may already be a
    list of tuples, a ``(cols, rows)`` pair, or a string."""
    if _is_cols_rows(value):
        cols, rows = value
        return list(rows), list(cols)
    if isinstance(value, list):
        return value, None
    if isinstance(value, str):
        try:
            parsed = ast.literal_eval(value)
            if isinstance(parsed, list):
                return parsed, None
        except (ValueError, SyntaxError):
            return None, None
    return None, None


# ---------------------------------------------------------------------------
# Component F1 (3b)
# ---------------------------------------------------------------------------


_COMPONENT_KEYS = (
    "select",
    "from",
    "where",
    "group_by",
    "having",
    "order_by",
    "limit",
)


def _component_pair_f1(gold, gen) -> float:
    """F1 between two component values (frozenset or tuple)."""
    if isinstance(gold, frozenset):
        gen_set = gen if isinstance(gen, frozenset) else frozenset()
        if not gold and not gen_set:
            return 1.0
        intersection = len(gold & gen_set)
        if intersection == 0:
            return 0.0
        precision = intersection / len(gen_set) if gen_set else 0.0
        recall = intersection / len(gold) if gold else 0.0
        if precision + recall == 0:
            return 0.0
        return 2 * precision * recall / (precision + recall)

    if isinstance(gold, tuple):
        gen_tup = gen if isinstance(gen, tuple) else ()
        if not gold and not gen_tup:
            return 1.0
        max_len = max(len(gold), len(gen_tup))
        if max_len == 0:
            return 1.0
        matches = sum(
            1
            for i, g in enumerate(gold)
            if i < len(gen_tup) and gen_tup[i] == g
        )
        precision = matches / len(gen_tup) if gen_tup else 0.0
        recall = matches / len(gold) if gold else 0.0
        if precision + recall == 0:
            return 0.0
        return 2 * precision * recall / (precision + recall)

    return 1.0 if gold == gen else 0.0


def check_component_f1(
    generated_sql: Optional[str],
    gold_sql: Optional[str],
) -> dict[str, float]:
    """SPIDER-style F1 per SQL clause, plus ``overall``.

    ``overall`` is the simple mean of the F1 of every clause that
    appears in the gold SQL. Returns all-zero when either query
    fails to parse.
    """
    breakdown = {k: 0.0 for k in _COMPONENT_KEYS}
    breakdown["overall"] = 0.0

    if not generated_sql or not gold_sql:
        return breakdown

    gen = _sql_components(generated_sql)
    gold = _sql_components(gold_sql)
    if gen is None or gold is None:
        return breakdown

    f1s = []
    for key in _COMPONENT_KEYS:
        if key not in gold:
            continue
        f1 = _component_pair_f1(gold[key], gen.get(key))
        breakdown[key] = f1
        f1s.append(f1)
    breakdown["overall"] = sum(f1s) / len(f1s) if f1s else 0.0
    return breakdown


# ---------------------------------------------------------------------------
# Row-level F1 (3c)
# ---------------------------------------------------------------------------


def compute_ves(
    ex_match: bool,
    gold_time_s: float,
    gen_time_s: float,
    cap: float = 4.0,
) -> float:
    """Valid Efficiency Score (BIRD, Li et al. 2023).

    ``VES = EX × sqrt(T_gold / T_gen)``, clamped to ``[0, cap]``.
    A failing query contributes 0; equal timings contribute 1; a
    16× faster query maxes out at the default cap of 4.
    """
    if not ex_match:
        return 0.0
    if gen_time_s is None or gen_time_s <= 0:
        gen_time_s = 1e-6
    if gold_time_s is None or gold_time_s <= 0:
        gold_time_s = 1e-6
    return min(math.sqrt(gold_time_s / gen_time_s), cap)


def check_row_f1(
    generated_result,
    expected_result,
    answer_spec: Optional[dict] = None,
) -> float:
    """Multiset F1 over result rows.

    Accepts the same input shapes as :func:`check_execution_match`
    and applies ``answer_spec.required_columns`` projection when
    present.  Order-insensitive: top-N queries that return 7 of 10
    correct rows score ~0.7 regardless of order.
    """
    if generated_result is None or expected_result is None:
        return 0.0

    spec = answer_spec or {}
    required = list(spec.get("required_columns") or [])

    gen_rows, gen_cols = _coerce_rows(generated_result)
    exp_rows, exp_cols = _coerce_rows(expected_result)
    if gen_rows is None or exp_rows is None:
        return 0.0

    if required and gen_cols and exp_cols:
        _, gen_rows = _project_columns(gen_cols, gen_rows, required)
        _, exp_rows = _project_columns(exp_cols, exp_rows, required)

    canon_gen = Counter(_canonicalize_row(r) for r in gen_rows)
    canon_exp = Counter(_canonicalize_row(r) for r in exp_rows)
    if not canon_gen and not canon_exp:
        return 1.0

    overlap = sum(
        min(canon_gen[k], canon_exp[k])
        for k in canon_gen.keys() & canon_exp.keys()
    )
    if overlap == 0:
        return 0.0
    precision = overlap / sum(canon_gen.values())
    recall = overlap / sum(canon_exp.values())
    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)
