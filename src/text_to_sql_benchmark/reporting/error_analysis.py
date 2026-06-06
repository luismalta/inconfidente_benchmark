"""Error analysis functions for benchmark results.

Classifies each result into one of four error types based on stored fields:

  success           — execution_match is True
  null_sql          — agent crashed or returned no SQL (infrastructure failure)
  exec_error        — SQL generated but failed to execute (schema/syntax gap)
  reasoning_failure — SQL executed but result is wrong (reasoning gap)
"""

from collections import defaultdict
from pathlib import Path

from text_to_sql_benchmark.evaluation.result import EvaluationResult

_LEVEL_ORDER = {"Easy": 0, "Medium": 1, "Hard": 2}

ERROR_TYPES = ("success", "null_sql", "exec_error", "reasoning_failure")


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------


def classify_result(r: EvaluationResult) -> str:
    """Return the error type for a single result."""
    if r.execution_match:
        return "success"
    if not r.generated_sql:
        return "null_sql"
    if r.generated_result is None:
        return "exec_error"
    return "reasoning_failure"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _count_acc() -> dict:
    return {t: 0 for t in ERROR_TYPES}


def _rates(counts: dict) -> dict:
    total = sum(counts[t] for t in ERROR_TYPES)
    out = dict(counts)
    out["total"] = total
    for t in ERROR_TYPES:
        out[f"{t}_rate"] = counts[t] / total if total else 0.0
    return out


# ---------------------------------------------------------------------------
# Overview
# ---------------------------------------------------------------------------


def error_taxonomy(results: list[EvaluationResult]) -> list[dict]:
    """Count and rate for each error type across all results."""
    counts = _count_acc()
    for r in results:
        counts[classify_result(r)] += 1
    total = len(results)
    out = []
    for t in ERROR_TYPES:
        out.append(
            {
                "type": t,
                "count": counts[t],
                "rate": counts[t] / total if total else 0.0,
            }
        )
    return out


# ---------------------------------------------------------------------------
# By single dimension
# ---------------------------------------------------------------------------


def _by_dim(results: list[EvaluationResult], key_fn) -> list[dict]:
    """Generic grouper: key_fn(result) -> group key."""
    stats: dict[str, dict] = defaultdict(_count_acc)
    keys: dict[str, str] = {}
    for r in results:
        k = key_fn(r)
        if k is None:
            continue
        stats[k][classify_result(r)] += 1
        keys[k] = k
    return [_rates(v) | {"_key": k} for k, v in stats.items()]


def by_model_error_type(results: list[EvaluationResult]) -> list[dict]:
    """Error type breakdown per model.

    Sorted by reasoning_failure_rate desc.
    """
    rows = _by_dim(results, lambda r: r.model)
    for row in rows:
        row["model"] = row.pop("_key")
    return sorted(
        rows, key=lambda x: x["reasoning_failure_rate"], reverse=True
    )


def by_agent_error_type(results: list[EvaluationResult]) -> list[dict]:
    """Error type breakdown per agent.

    Sorted by reasoning_failure_rate desc.
    """
    rows = _by_dim(results, lambda r: r.agent)
    for row in rows:
        row["agent"] = row.pop("_key")
    return sorted(
        rows, key=lambda x: x["reasoning_failure_rate"], reverse=True
    )


def by_combo_error_type(results: list[EvaluationResult]) -> list[dict]:
    """Error breakdown per model×agent×params combo.

    Sorted by (null_sql_rate + exec_error_rate) desc — worst infra first.
    """
    rows = _by_dim(
        results,
        lambda r: f"{r.model}|{r.agent}|{r.params_label}",
    )
    for row in rows:
        row["combo"] = row.pop("_key")
    return sorted(
        rows,
        key=lambda x: x["null_sql_rate"] + x["exec_error_rate"],
        reverse=True,
    )


def by_difficulty_error_type(results: list[EvaluationResult]) -> list[dict]:
    """Error breakdown per difficulty level, ordered Easy→Medium→Hard."""
    rows = _by_dim(results, lambda r: r.level)
    for row in rows:
        row["level"] = row.pop("_key")
    return sorted(
        rows, key=lambda x: _LEVEL_ORDER.get(x["level"], 999)
    )


def by_persona_error_type(results: list[EvaluationResult]) -> list[dict]:
    """Error breakdown per persona (skips None).

    Sorted by reasoning_failure_rate desc.
    """
    rows = _by_dim(results, lambda r: r.persona)
    for row in rows:
        row["persona"] = row.pop("_key")
    return sorted(
        rows, key=lambda x: x["reasoning_failure_rate"], reverse=True
    )


def by_phrasing_style_error_type(
    results: list[EvaluationResult],
) -> list[dict]:
    """Error breakdown per phrasing_style.

    Sorted by reasoning_failure_rate desc.
    """
    rows = _by_dim(results, lambda r: r.phrasing_style)
    for row in rows:
        row["phrasing_style"] = row.pop("_key")
    return sorted(
        rows, key=lambda x: x["reasoning_failure_rate"], reverse=True
    )


# ---------------------------------------------------------------------------
# Fan-out dimensions (list fields)
# ---------------------------------------------------------------------------


def _by_list_dim(
    results: list[EvaluationResult], list_attr: str
) -> list[dict]:
    """Fan-out grouper: each result contributes once per item in list_attr."""
    stats: dict[str, dict] = defaultdict(_count_acc)
    for r in results:
        items = getattr(r, list_attr) or []
        etype = classify_result(r)
        for item in items:
            stats[item][etype] += 1
    return [_rates(v) | {"_key": k} for k, v in stats.items()]


def by_sql_feature_error_type(results: list[EvaluationResult]) -> list[dict]:
    """Error breakdown per SQL feature (fan-out).

    Sorted by reasoning_failure_rate desc.
    """
    rows = _by_list_dim(results, "sql_features")
    for row in rows:
        row["sql_feature"] = row.pop("_key")
    return sorted(
        rows, key=lambda x: x["reasoning_failure_rate"], reverse=True
    )


def by_table_error_type(results: list[EvaluationResult]) -> list[dict]:
    """Error breakdown per table (fan-out).

    Sorted by reasoning_failure_rate desc.
    """
    rows = _by_list_dim(results, "tables")
    for row in rows:
        row["table"] = row.pop("_key")
    return sorted(
        rows, key=lambda x: x["reasoning_failure_rate"], reverse=True
    )


# ---------------------------------------------------------------------------
# Cross-dimension for weakness report
# ---------------------------------------------------------------------------


def _cross_dim_reasoning(
    results: list[EvaluationResult],
    group_a_fn,
    list_attr: str,
    key_a: str,
    key_b: str,
) -> list[dict]:
    """Cross-tabulate group_a × list_attr by reasoning_failure_rate."""
    stats: dict[tuple, dict] = defaultdict(
        lambda: {"reasoning_failure": 0, "total": 0}
    )
    for r in results:
        a = group_a_fn(r)
        items = getattr(r, list_attr) or []
        etype = classify_result(r)
        for item in items:
            s = stats[(a, item)]
            s["total"] += 1
            if etype == "reasoning_failure":
                s["reasoning_failure"] += 1
    rows = []
    for (a, b), s in stats.items():
        t = s["total"]
        rows.append(
            {
                key_a: a,
                key_b: b,
                "reasoning_failure": s["reasoning_failure"],
                "total": t,
                "reasoning_failure_rate": (
                    s["reasoning_failure"] / t if t else 0.0
                ),
            }
        )
    return rows


def weakness_report(results: list[EvaluationResult]) -> dict:
    """Identify the top weak spots across model/agent/feature/table dimensions.

    Returns:
        infrastructure_worst   — top 5 combos by null_sql+exec_error rate
        schema_worst           — top 10 model×sql_feature by exec_error rate
        reasoning_worst        — top 10 model×sql_feature by reasoning_failure
        reasoning_worst_table  — top 10 model×table by reasoning_failure_rate
    """
    # Infrastructure worst — combos
    combos = by_combo_error_type(results)
    infra_worst = [
        {
            "combo": c["combo"],
            "null_sql_rate": c["null_sql_rate"],
            "exec_error_rate": c["exec_error_rate"],
            "infra_total_rate": (
                c["null_sql_rate"] + c["exec_error_rate"]
            ),
            "total": c["total"],
        }
        for c in combos[:5]
    ]

    # Schema worst — model × sql_feature by exec_error_rate
    schema_stats: dict[tuple, dict] = defaultdict(
        lambda: {"exec_error": 0, "total": 0}
    )
    for r in results:
        etype = classify_result(r)
        for feat in r.sql_features or []:
            s = schema_stats[(r.model, feat)]
            s["total"] += 1
            if etype == "exec_error":
                s["exec_error"] += 1
    schema_rows = [
        {
            "model": m,
            "sql_feature": f,
            "exec_error": s["exec_error"],
            "total": s["total"],
            "exec_error_rate": (
                s["exec_error"] / s["total"] if s["total"] else 0.0
            ),
        }
        for (m, f), s in schema_stats.items()
    ]
    schema_worst = sorted(
        schema_rows,
        key=lambda x: x["exec_error_rate"],
        reverse=True,
    )[:10]

    # Reasoning worst — model × sql_feature
    reasoning_by_feature = _cross_dim_reasoning(
        results,
        lambda r: r.model,
        "sql_features",
        "model",
        "sql_feature",
    )
    reasoning_worst = sorted(
        reasoning_by_feature,
        key=lambda x: x["reasoning_failure_rate"],
        reverse=True,
    )[:10]

    # Reasoning worst — model × table
    reasoning_by_table = _cross_dim_reasoning(
        results,
        lambda r: r.model,
        "tables",
        "model",
        "table",
    )
    reasoning_worst_table = sorted(
        reasoning_by_table,
        key=lambda x: x["reasoning_failure_rate"],
        reverse=True,
    )[:10]

    return {
        "infrastructure_worst": infra_worst,
        "schema_worst": schema_worst,
        "reasoning_worst": reasoning_worst,
        "reasoning_worst_table": reasoning_worst_table,
    }


# ---------------------------------------------------------------------------
# Plots
# ---------------------------------------------------------------------------


def plot_error_type_by_model(
    results: list[EvaluationResult], output_dir: str
) -> str | None:
    """Stacked horizontal bar: model × error type breakdown."""
    try:
        import matplotlib.pyplot as plt
        import numpy as np
    except ImportError:
        return None

    data = by_model_error_type(results)
    if not data:
        return None

    models = [d["model"] for d in data]
    colors = {
        "success": "#4caf50",
        "reasoning_failure": "#ff9800",
        "exec_error": "#f44336",
        "null_sql": "#9c27b0",
    }
    order = ["success", "reasoning_failure", "exec_error", "null_sql"]

    y = np.arange(len(models))
    h = max(4, len(models) * 0.5)
    fig, ax = plt.subplots(figsize=(10, h))

    lefts = np.zeros(len(models))
    for etype in order:
        vals = np.array([d[f"{etype}_rate"] * 100 for d in data])
        ax.barh(y, vals, left=lefts, label=etype, color=colors[etype])
        lefts += vals

    ax.set_yticks(y)
    ax.set_yticklabels(models)
    ax.set_xlabel("% of cases")
    ax.set_title("Error Type Breakdown by Model")
    ax.legend(loc="lower right")
    ax.set_xlim(0, 100)
    plt.tight_layout()

    path = str(Path(output_dir) / "error_by_model.png")
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path


def plot_error_type_by_agent(
    results: list[EvaluationResult], output_dir: str
) -> str | None:
    """Stacked horizontal bar: agent × error type breakdown."""
    try:
        import matplotlib.pyplot as plt
        import numpy as np
    except ImportError:
        return None

    data = by_agent_error_type(results)
    if not data:
        return None

    agents = [d["agent"] for d in data]
    colors = {
        "success": "#4caf50",
        "reasoning_failure": "#ff9800",
        "exec_error": "#f44336",
        "null_sql": "#9c27b0",
    }
    order = ["success", "reasoning_failure", "exec_error", "null_sql"]

    y = np.arange(len(agents))
    h = max(4, len(agents) * 0.6)
    fig, ax = plt.subplots(figsize=(10, h))

    lefts = np.zeros(len(agents))
    for etype in order:
        vals = np.array([d[f"{etype}_rate"] * 100 for d in data])
        ax.barh(y, vals, left=lefts, label=etype, color=colors[etype])
        lefts += vals

    ax.set_yticks(y)
    ax.set_yticklabels(agents)
    ax.set_xlabel("% of cases")
    ax.set_title("Error Type Breakdown by Agent")
    ax.legend(loc="lower right")
    ax.set_xlim(0, 100)
    plt.tight_layout()

    path = str(Path(output_dir) / "error_by_agent.png")
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path


def plot_reasoning_failure_by_feature(
    results: list[EvaluationResult], output_dir: str
) -> str | None:
    """Horizontal bar: reasoning_failure_rate per SQL feature."""
    try:
        import matplotlib.pyplot as plt
        import numpy as np
    except ImportError:
        return None

    data = by_sql_feature_error_type(results)
    if not data:
        return None

    features = [d["sql_feature"] for d in data]
    vals = [d["reasoning_failure_rate"] * 100 for d in data]

    h = max(4, len(features) * 0.4)
    fig, ax = plt.subplots(figsize=(10, h))
    y = np.arange(len(features))
    ax.barh(y, vals, color="#ff9800")
    ax.set_yticks(y)
    ax.set_yticklabels(features)
    ax.set_xlabel("Reasoning Failure Rate (%)")
    ax.set_title("Reasoning Failures by SQL Feature")
    ax.set_xlim(0, 100)
    plt.tight_layout()

    path = str(Path(output_dir) / "reasoning_by_feature.png")
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path


def plot_reasoning_failure_by_model_feature(
    results: list[EvaluationResult], output_dir: str
) -> str | None:
    """Heatmap: model × sql_feature → reasoning_failure_rate."""
    try:
        import matplotlib.pyplot as plt
        import numpy as np
    except ImportError:
        return None

    rows = _cross_dim_reasoning(
        results,
        lambda r: r.model,
        "sql_features",
        "model",
        "sql_feature",
    )
    if not rows:
        return None

    models = sorted({r["model"] for r in rows})
    features = sorted({r["sql_feature"] for r in rows})
    lookup = {
        (r["model"], r["sql_feature"]): r["reasoning_failure_rate"] * 100
        for r in rows
    }

    mat = np.array(
        [
            [lookup.get((m, f), float("nan")) for f in features]
            for m in models
        ]
    )

    w = max(8, len(features) * 0.7)
    h = max(4, len(models) * 0.6)
    fig, ax = plt.subplots(figsize=(w, h))
    im = ax.imshow(
        mat, aspect="auto", cmap="RdYlGn_r", vmin=0, vmax=100
    )
    plt.colorbar(im, ax=ax, label="Reasoning Failure %")
    ax.set_xticks(range(len(features)))
    ax.set_xticklabels(features, rotation=45, ha="right", fontsize=8)
    ax.set_yticks(range(len(models)))
    ax.set_yticklabels(models)
    ax.set_title("Reasoning Failure Rate — Model × SQL Feature")
    plt.tight_layout()

    path = str(
        Path(output_dir) / "reasoning_model_feature_heatmap.png"
    )
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path


def plot_error_taxonomy_overview(
    results: list[EvaluationResult], output_dir: str
) -> str | None:
    """Donut chart: overall error type distribution."""
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        return None

    taxonomy = error_taxonomy(results)
    labels = [r["type"] for r in taxonomy]
    sizes = [r["count"] for r in taxonomy]
    if not any(sizes):
        return None

    colors = ["#4caf50", "#9c27b0", "#f44336", "#ff9800"]
    fig, ax = plt.subplots(figsize=(7, 7))
    wedges, texts, autotexts = ax.pie(
        sizes,
        labels=labels,
        colors=colors,
        autopct="%1.1f%%",
        startangle=90,
        wedgeprops={"width": 0.5},
    )
    for t in autotexts:
        t.set_fontsize(10)
    ax.set_title("Error Taxonomy Overview", fontsize=14, pad=20)
    plt.tight_layout()

    path = str(Path(output_dir) / "error_taxonomy_donut.png")
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path


def plot_error_type_by_difficulty(
    results: list[EvaluationResult], output_dir: str
) -> str | None:
    """Stacked horizontal bar: difficulty level × error type breakdown."""
    try:
        import matplotlib.pyplot as plt
        import numpy as np
    except ImportError:
        return None

    data = by_difficulty_error_type(results)
    if not data:
        return None

    levels = [d["level"] for d in data]
    colors = {
        "success": "#4caf50",
        "reasoning_failure": "#ff9800",
        "exec_error": "#f44336",
        "null_sql": "#9c27b0",
    }
    order = ["success", "reasoning_failure", "exec_error", "null_sql"]

    y = np.arange(len(levels))
    fig, ax = plt.subplots(figsize=(10, max(3, len(levels) * 0.8)))
    lefts = np.zeros(len(levels))
    for etype in order:
        vals = np.array([d[f"{etype}_rate"] * 100 for d in data])
        ax.barh(y, vals, left=lefts, label=etype, color=colors[etype])
        lefts += vals

    ax.set_yticks(y)
    ax.set_yticklabels(levels)
    ax.set_xlabel("% of cases")
    ax.set_title("Error Type Breakdown by Difficulty")
    ax.legend(loc="lower right")
    ax.set_xlim(0, 100)
    plt.tight_layout()

    path = str(Path(output_dir) / "error_by_difficulty.png")
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path


def plot_reasoning_failure_by_persona(
    results: list[EvaluationResult], output_dir: str
) -> str | None:
    """Horizontal bar: reasoning_failure_rate per persona."""
    try:
        import matplotlib.pyplot as plt
        import numpy as np
    except ImportError:
        return None

    data = by_persona_error_type(results)
    if not data:
        return None

    labels = [d["persona"] for d in data]
    vals = [d["reasoning_failure_rate"] * 100 for d in data]

    fig, ax = plt.subplots(figsize=(8, max(3, len(labels) * 0.6)))
    y = np.arange(len(labels))
    ax.barh(y, vals, color="#ff9800")
    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.set_xlabel("Reasoning Failure Rate (%)")
    ax.set_title("Reasoning Failures by Persona")
    ax.set_xlim(0, 100)
    plt.tight_layout()

    path = str(Path(output_dir) / "reasoning_by_persona.png")
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path


def plot_reasoning_failure_by_phrasing_style(
    results: list[EvaluationResult], output_dir: str
) -> str | None:
    """Horizontal bar: reasoning_failure_rate per phrasing style."""
    try:
        import matplotlib.pyplot as plt
        import numpy as np
    except ImportError:
        return None

    data = by_phrasing_style_error_type(results)
    if not data:
        return None

    labels = [d["phrasing_style"] for d in data]
    vals = [d["reasoning_failure_rate"] * 100 for d in data]

    fig, ax = plt.subplots(figsize=(8, max(3, len(labels) * 0.6)))
    y = np.arange(len(labels))
    ax.barh(y, vals, color="#ff9800")
    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.set_xlabel("Reasoning Failure Rate (%)")
    ax.set_title("Reasoning Failures by Phrasing Style")
    ax.set_xlim(0, 100)
    plt.tight_layout()

    path = str(Path(output_dir) / "reasoning_by_phrasing_style.png")
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path


def plot_reasoning_failure_by_table(
    results: list[EvaluationResult], output_dir: str
) -> str | None:
    """Horizontal bar: reasoning_failure_rate per table (top 15)."""
    try:
        import matplotlib.pyplot as plt
        import numpy as np
    except ImportError:
        return None

    data = by_table_error_type(results)[:15]
    if not data:
        return None

    labels = [d["table"] for d in data]
    vals = [d["reasoning_failure_rate"] * 100 for d in data]

    h = max(4, len(labels) * 0.45)
    fig, ax = plt.subplots(figsize=(10, h))
    y = np.arange(len(labels))
    ax.barh(y, vals, color="#ff9800")
    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.set_xlabel("Reasoning Failure Rate (%)")
    ax.set_title("Reasoning Failures by Table (top 15)")
    ax.set_xlim(0, 100)
    plt.tight_layout()

    path = str(Path(output_dir) / "reasoning_by_table.png")
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path


def plot_reasoning_failure_by_model_table(
    results: list[EvaluationResult], output_dir: str
) -> str | None:
    """Heatmap: model × table → reasoning_failure_rate."""
    try:
        import matplotlib.pyplot as plt
        import numpy as np
    except ImportError:
        return None

    rows = _cross_dim_reasoning(
        results,
        lambda r: r.model,
        "tables",
        "model",
        "table",
    )
    if not rows:
        return None

    models = sorted({r["model"] for r in rows})
    tables = sorted({r["table"] for r in rows})
    lookup = {
        (r["model"], r["table"]): r["reasoning_failure_rate"] * 100
        for r in rows
    }

    mat = np.array(
        [
            [lookup.get((m, t), float("nan")) for t in tables]
            for m in models
        ]
    )

    w = max(8, len(tables) * 0.7)
    h = max(4, len(models) * 0.6)
    fig, ax = plt.subplots(figsize=(w, h))
    im = ax.imshow(
        mat, aspect="auto", cmap="RdYlGn_r", vmin=0, vmax=100
    )
    plt.colorbar(im, ax=ax, label="Reasoning Failure %")
    ax.set_xticks(range(len(tables)))
    ax.set_xticklabels(
        tables, rotation=45, ha="right", fontsize=8
    )
    ax.set_yticks(range(len(models)))
    ax.set_yticklabels(models)
    ax.set_title("Reasoning Failure Rate — Model × Table")
    plt.tight_layout()

    path = str(
        Path(output_dir) / "reasoning_model_table_heatmap.png"
    )
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path


def generate_error_plots(
    results: list[EvaluationResult], output_dir: str
) -> list[str]:
    """Generate all error analysis plots; return list of saved paths."""
    saved = []
    for fn in (
        plot_error_taxonomy_overview,
        plot_error_type_by_model,
        plot_error_type_by_agent,
        plot_error_type_by_difficulty,
        plot_reasoning_failure_by_feature,
        plot_reasoning_failure_by_persona,
        plot_reasoning_failure_by_phrasing_style,
        plot_reasoning_failure_by_table,
        plot_reasoning_failure_by_model_feature,
        plot_reasoning_failure_by_model_table,
    ):
        try:
            path = fn(results, output_dir)
            if path:
                saved.append(path)
        except Exception:
            pass
    return saved
