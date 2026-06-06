"""Analysis functions for benchmark results."""

import math
from collections import defaultdict
from pathlib import Path

from text_to_sql_benchmark.evaluation.result import EvaluationResult

_LEVEL_ORDER = {"Easy": 0, "Medium": 1, "Hard": 2}


def _agg(stats: dict[str, dict]) -> list[dict]:
    """Convert a {key: {em, ex, n}} accumulator to a list of dicts."""
    result = []
    for key, s in stats.items():
        n = s["n"]
        entry = {**s, "em": s["em"] / n, "ex": s["ex"] / n}
        result.append(entry)
    return result


def _acc() -> dict:
    return {"em": 0, "ex": 0, "n": 0}


def by_model(results: list[EvaluationResult]) -> list[dict]:
    """EM%, EX%, N per model, sorted by EX% desc."""
    stats: dict[str, dict] = defaultdict(_acc)
    for r in results:
        s = stats[r.model]
        s["em"] += int(r.exact_match)
        s["ex"] += int(r.execution_match)
        s["n"] += 1
        s["model"] = r.model
    return sorted(_agg(stats), key=lambda x: x["ex"], reverse=True)


def by_agent(results: list[EvaluationResult]) -> list[dict]:
    """EM%, EX%, N per agent, sorted by EX% desc."""
    stats: dict[str, dict] = defaultdict(_acc)
    for r in results:
        s = stats[r.agent]
        s["em"] += int(r.exact_match)
        s["ex"] += int(r.execution_match)
        s["n"] += 1
        s["agent"] = r.agent
    return sorted(_agg(stats), key=lambda x: x["ex"], reverse=True)


def by_difficulty(results: list[EvaluationResult]) -> list[dict]:
    """EM%, EX%, N per level, ordered Easy→Medium→Hard."""
    stats: dict[str, dict] = defaultdict(_acc)
    for r in results:
        s = stats[r.level]
        s["em"] += int(r.exact_match)
        s["ex"] += int(r.execution_match)
        s["n"] += 1
        s["level"] = r.level
    return sorted(
        _agg(stats),
        key=lambda x: _LEVEL_ORDER.get(x["level"], 999),
    )


def by_config(results: list[EvaluationResult]) -> list[dict]:
    """EM%, EX%, N per config = model×agent×params_label."""
    stats: dict[str, dict] = defaultdict(_acc)
    for r in results:
        key = f"{r.model}|{r.agent}|{r.params_label}"
        s = stats[key]
        s["em"] += int(r.exact_match)
        s["ex"] += int(r.execution_match)
        s["n"] += 1
        s["config"] = key
        s["model"] = r.model
        s["agent"] = r.agent
        s["params_label"] = r.params_label
    return sorted(_agg(stats), key=lambda x: x["ex"], reverse=True)


def by_model_difficulty(
    results: list[EvaluationResult],
) -> list[dict]:
    """EM%, EX%, N per (model, level) pair."""
    stats: dict[tuple, dict] = defaultdict(_acc)
    for r in results:
        key = (r.model, r.level)
        s = stats[key]
        s["em"] += int(r.exact_match)
        s["ex"] += int(r.execution_match)
        s["n"] += 1
        s["model"] = r.model
        s["level"] = r.level
    return sorted(
        _agg(stats),
        key=lambda x: (x["model"], _LEVEL_ORDER.get(x["level"], 999)),
    )


def by_persona(results: list[EvaluationResult]) -> list[dict]:
    """EM%, EX%, N per persona, sorted by EX% desc."""
    stats: dict[str, dict] = defaultdict(_acc)
    for r in results:
        if not r.persona:
            continue
        s = stats[r.persona]
        s["em"] += int(r.exact_match)
        s["ex"] += int(r.execution_match)
        s["n"] += 1
        s["persona"] = r.persona
    return sorted(_agg(stats), key=lambda x: x["ex"], reverse=True)


def by_persona_difficulty(
    results: list[EvaluationResult],
) -> list[dict]:
    """EM%, EX%, N per (persona, level) pair."""
    stats: dict[tuple, dict] = defaultdict(_acc)
    for r in results:
        if not r.persona:
            continue
        key = (r.persona, r.level)
        s = stats[key]
        s["em"] += int(r.exact_match)
        s["ex"] += int(r.execution_match)
        s["n"] += 1
        s["persona"] = r.persona
        s["level"] = r.level
    return sorted(
        _agg(stats),
        key=lambda x: (x["persona"], _LEVEL_ORDER.get(x["level"], 999)),
    )


def by_phrasing_style(results: list[EvaluationResult]) -> list[dict]:
    """EM%, EX%, N per phrasing_style, sorted by EX% desc."""
    stats: dict[str, dict] = defaultdict(_acc)
    for r in results:
        if not r.phrasing_style:
            continue
        s = stats[r.phrasing_style]
        s["em"] += int(r.exact_match)
        s["ex"] += int(r.execution_match)
        s["n"] += 1
        s["phrasing_style"] = r.phrasing_style
    return sorted(_agg(stats), key=lambda x: x["ex"], reverse=True)


def by_phrasing_style_difficulty(
    results: list[EvaluationResult],
) -> list[dict]:
    """EM%, EX%, N per (phrasing_style, level) pair."""
    stats: dict[tuple, dict] = defaultdict(_acc)
    for r in results:
        if not r.phrasing_style:
            continue
        key = (r.phrasing_style, r.level)
        s = stats[key]
        s["em"] += int(r.exact_match)
        s["ex"] += int(r.execution_match)
        s["n"] += 1
        s["phrasing_style"] = r.phrasing_style
        s["level"] = r.level
    return sorted(
        _agg(stats),
        key=lambda x: (
            x["phrasing_style"],
            _LEVEL_ORDER.get(x["level"], 999),
        ),
    )


def by_sql_feature(results: list[EvaluationResult]) -> list[dict]:
    """EM%, EX%, N per SQL feature (fan-out over sql_features list)."""
    stats: dict[str, dict] = defaultdict(_acc)
    for r in results:
        for feat in r.sql_features or []:
            s = stats[feat]
            s["em"] += int(r.exact_match)
            s["ex"] += int(r.execution_match)
            s["n"] += 1
            s["feature"] = feat
    return sorted(_agg(stats), key=lambda x: x["ex"], reverse=True)


def by_table(results: list[EvaluationResult]) -> list[dict]:
    """EM%, EX%, N per table (fan-out over tables list)."""
    stats: dict[str, dict] = defaultdict(_acc)
    for r in results:
        for tbl in r.tables or []:
            s = stats[tbl]
            s["em"] += int(r.exact_match)
            s["ex"] += int(r.execution_match)
            s["n"] += 1
            s["table"] = tbl
    return sorted(_agg(stats), key=lambda x: x["ex"], reverse=True)


def by_table_difficulty(
    results: list[EvaluationResult],
) -> list[dict]:
    """EM%, EX%, N per (table, level) pair."""
    stats: dict[tuple, dict] = defaultdict(_acc)
    for r in results:
        for tbl in r.tables or []:
            key = (tbl, r.level)
            s = stats[key]
            s["em"] += int(r.exact_match)
            s["ex"] += int(r.execution_match)
            s["n"] += 1
            s["table"] = tbl
            s["level"] = r.level
    return sorted(
        _agg(stats),
        key=lambda x: (x["table"], _LEVEL_ORDER.get(x["level"], 999)),
    )


# ---------------------------------------------------------------------------
# Plot helpers
# ---------------------------------------------------------------------------


def _require_matplotlib():
    try:
        import matplotlib.pyplot as plt

        return plt
    except ImportError:
        raise ImportError(
            "matplotlib is required for plotting. "
            "Install with: uv add matplotlib"
        )


def _plot_bar(
    data: list[dict],
    key: str,
    title: str,
    filename: str,
    output_dir: str,
) -> str:
    """Horizontal bar chart with EM% and EX% per category."""
    plt = _require_matplotlib()
    if not data:
        raise ValueError("No data to plot")

    labels = [str(d[key]) for d in data]
    em_vals = [d["em"] * 100 for d in data]
    ex_vals = [d["ex"] * 100 for d in data]
    n_rows = len(labels)
    y = list(range(n_rows))

    fig, ax = plt.subplots(figsize=(10, max(4, n_rows * 0.5 + 1)))
    bar_h = 0.35
    ax.barh(
        [yi + bar_h / 2 for yi in y],
        ex_vals,
        height=bar_h,
        label="EX%",
        color="#4CAF50",
    )
    ax.barh(
        [yi - bar_h / 2 for yi in y],
        em_vals,
        height=bar_h,
        label="EM%",
        color="#2196F3",
    )
    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.set_xlabel("Score (%)")
    ax.set_xlim(0, 105)
    ax.set_title(title)
    ax.legend()
    ax.invert_yaxis()
    fig.tight_layout()

    output_path = Path(output_dir) / filename
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=100)
    plt.close(fig)
    return str(output_path)


def _plot_cross_heatmap(
    data: list[dict],
    row_key: str,
    col_key: str,
    metric: str,
    title: str,
    filename: str,
    output_dir: str,
    col_order: list[str] | None = None,
) -> str:
    """Pivot (row_key × col_key) → heatmap, annotated with metric %."""
    plt = _require_matplotlib()
    if not data:
        raise ValueError("No data to plot")

    rows_set = sorted({d[row_key] for d in data})
    if col_order:
        cols_set = [c for c in col_order if any(d[col_key] == c for d in data)]
        extras = sorted({d[col_key] for d in data} - set(col_order))
        cols_set = cols_set + extras
    else:
        cols_set = sorted(
            {d[col_key] for d in data},
            key=lambda c: _LEVEL_ORDER.get(c, c),
        )

    r_idx = {r: i for i, r in enumerate(rows_set)}
    c_idx = {c: i for i, c in enumerate(cols_set)}
    heatmap = [[float("nan")] * len(cols_set) for _ in range(len(rows_set))]
    for d in data:
        heatmap[r_idx[d[row_key]]][c_idx[d[col_key]]] = d[metric] * 100

    w = max(5, len(cols_set) * 1.5 + 1)
    h = max(4, len(rows_set) * 0.6 + 1)
    fig, ax = plt.subplots(figsize=(w, h))
    im = ax.imshow(heatmap, cmap="RdYlGn", aspect="auto", vmin=0, vmax=100)
    ax.set_xticks(range(len(cols_set)))
    ax.set_yticks(range(len(rows_set)))
    ax.set_xticklabels(cols_set, rotation=30, ha="right")
    ax.set_yticklabels(rows_set)
    ax.set_xlabel(col_key.replace("_", " ").title())
    ax.set_ylabel(row_key.replace("_", " ").title())
    ax.set_title(title)
    cbar = plt.colorbar(im, ax=ax)
    cbar.set_label(f"{metric.upper()} %")

    for i in range(len(rows_set)):
        for j in range(len(cols_set)):
            val = heatmap[i][j]
            if not math.isnan(val):
                ax.text(
                    j,
                    i,
                    f"{val:.0f}",
                    ha="center",
                    va="center",
                    color="black",
                    fontsize=9,
                )

    fig.tight_layout()
    output_path = Path(output_dir) / filename
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=100)
    plt.close(fig)
    return str(output_path)


# ---------------------------------------------------------------------------
# Named plot functions
# ---------------------------------------------------------------------------


def plot_model_agent_heatmap(
    results: list[EvaluationResult],
    output_dir: str,
) -> str:
    """Heatmap of EX% with model as rows and agent as columns."""
    data = []
    stats: dict[tuple, list] = {}
    for r in results:
        key = (r.model, r.agent)
        stats.setdefault(key, []).append(r.execution_match)
    for (model, agent), matches in stats.items():
        data.append(
            {
                "model": model,
                "agent": agent,
                "ex": sum(matches) / len(matches),
            }
        )
    return _plot_cross_heatmap(
        data,
        "model",
        "agent",
        "ex",
        "Model vs Agent: Execution Match %",
        "model_agent_heatmap.png",
        output_dir,
    )


def plot_model_difficulty_heatmap(
    results: list[EvaluationResult],
    output_dir: str,
) -> str:
    """Heatmap of EX% per model × difficulty."""
    return _plot_cross_heatmap(
        by_model_difficulty(results),
        "model",
        "level",
        "ex",
        "Model vs Difficulty: Execution Match %",
        "model_difficulty_heatmap.png",
        output_dir,
        col_order=["Easy", "Medium", "Hard"],
    )


def plot_persona_bar(
    results: list[EvaluationResult],
    output_dir: str,
) -> str:
    return _plot_bar(
        by_persona(results),
        "persona",
        "Persona: EM% vs EX%",
        "persona_bar.png",
        output_dir,
    )


def plot_persona_difficulty_heatmap(
    results: list[EvaluationResult],
    output_dir: str,
) -> str:
    return _plot_cross_heatmap(
        by_persona_difficulty(results),
        "persona",
        "level",
        "ex",
        "Persona vs Difficulty: Execution Match %",
        "persona_difficulty_heatmap.png",
        output_dir,
        col_order=["Easy", "Medium", "Hard"],
    )


def plot_phrasing_style_bar(
    results: list[EvaluationResult],
    output_dir: str,
) -> str:
    return _plot_bar(
        by_phrasing_style(results),
        "phrasing_style",
        "Phrasing Style: EM% vs EX%",
        "phrasing_style_bar.png",
        output_dir,
    )


def plot_phrasing_style_difficulty_heatmap(
    results: list[EvaluationResult],
    output_dir: str,
) -> str:
    return _plot_cross_heatmap(
        by_phrasing_style_difficulty(results),
        "phrasing_style",
        "level",
        "ex",
        "Phrasing Style vs Difficulty: Execution Match %",
        "phrasing_style_difficulty_heatmap.png",
        output_dir,
        col_order=["Easy", "Medium", "Hard"],
    )


def plot_sql_feature_bar(
    results: list[EvaluationResult],
    output_dir: str,
) -> str:
    return _plot_bar(
        by_sql_feature(results),
        "feature",
        "SQL Feature: EM% vs EX%",
        "sql_feature_bar.png",
        output_dir,
    )


def plot_table_bar(
    results: list[EvaluationResult],
    output_dir: str,
) -> str:
    return _plot_bar(
        by_table(results),
        "table",
        "Table: EM% vs EX%",
        "table_bar.png",
        output_dir,
    )


def plot_table_difficulty_heatmap(
    results: list[EvaluationResult],
    output_dir: str,
) -> str:
    return _plot_cross_heatmap(
        by_table_difficulty(results),
        "table",
        "level",
        "ex",
        "Table vs Difficulty: Execution Match %",
        "table_difficulty_heatmap.png",
        output_dir,
        col_order=["Easy", "Medium", "Hard"],
    )


def generate_all_plots(
    results: list[EvaluationResult],
    output_dir: str,
) -> list[str]:
    """Generate all standard plots. Returns list of saved paths."""
    plots = [
        plot_model_agent_heatmap,
        plot_model_difficulty_heatmap,
        plot_persona_bar,
        plot_persona_difficulty_heatmap,
        plot_phrasing_style_bar,
        plot_phrasing_style_difficulty_heatmap,
        plot_sql_feature_bar,
        plot_table_bar,
        plot_table_difficulty_heatmap,
    ]
    saved = []
    for fn in plots:
        try:
            saved.append(fn(results, output_dir))
        except (ValueError, ImportError):
            pass
    return saved
