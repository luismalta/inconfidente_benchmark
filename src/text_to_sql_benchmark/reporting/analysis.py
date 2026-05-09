"""Analysis functions for benchmark results."""

from collections import defaultdict

from text_to_sql_benchmark.evaluation.result import EvaluationResult


def by_model(results: list[EvaluationResult]) -> list[dict]:
    """EM%, EX%, N per model, sorted by EX% desc."""
    if not results:
        return []

    model_stats = defaultdict(lambda: {
        "em": 0,
        "ex": 0,
        "n": 0,
    })

    for r in results:
        stats = model_stats[r.model]
        stats["em"] += int(r.exact_match)
        stats["ex"] += int(r.execution_match)
        stats["n"] += 1

    result = []
    for model, stats in model_stats.items():
        n = stats["n"]
        result.append({
            "model": model,
            "em": stats["em"] / n,
            "ex": stats["ex"] / n,
            "n": n,
        })

    return sorted(result, key=lambda x: x["ex"], reverse=True)


def by_agent(results: list[EvaluationResult]) -> list[dict]:
    """EM%, EX%, N per agent, sorted by EX% desc."""
    if not results:
        return []

    agent_stats = defaultdict(lambda: {
        "em": 0,
        "ex": 0,
        "n": 0,
    })

    for r in results:
        stats = agent_stats[r.agent]
        stats["em"] += int(r.exact_match)
        stats["ex"] += int(r.execution_match)
        stats["n"] += 1

    result = []
    for agent, stats in agent_stats.items():
        n = stats["n"]
        result.append({
            "agent": agent,
            "em": stats["em"] / n,
            "ex": stats["ex"] / n,
            "n": n,
        })

    return sorted(result, key=lambda x: x["ex"], reverse=True)


def by_difficulty(results: list[EvaluationResult]) -> list[dict]:
    """EM%, EX%, N per level (Easy/Medium/Hard), ordered Easy→Medium→Hard."""
    if not results:
        return []

    difficulty_order = {"Easy": 0, "Medium": 1, "Hard": 2}

    level_stats = defaultdict(lambda: {
        "em": 0,
        "ex": 0,
        "n": 0,
    })

    for r in results:
        stats = level_stats[r.level]
        stats["em"] += int(r.exact_match)
        stats["ex"] += int(r.execution_match)
        stats["n"] += 1

    result = []
    for level, stats in level_stats.items():
        n = stats["n"]
        result.append({
            "level": level,
            "em": stats["em"] / n,
            "ex": stats["ex"] / n,
            "n": n,
        })

    return sorted(
        result,
        key=lambda x: difficulty_order.get(x["level"], 999),
    )


def by_config(results: list[EvaluationResult]) -> list[dict]:
    """EM%, EX%, N per config = model×agent×params_label, sorted by EX%."""
    if not results:
        return []

    config_stats = defaultdict(lambda: {
        "em": 0,
        "ex": 0,
        "n": 0,
        "model": None,
        "agent": None,
        "params_label": None,
    })

    for r in results:
        config_key = f"{r.model}|{r.agent}|{r.params_label}"
        stats = config_stats[config_key]
        stats["em"] += int(r.exact_match)
        stats["ex"] += int(r.execution_match)
        stats["n"] += 1
        stats["model"] = r.model
        stats["agent"] = r.agent
        stats["params_label"] = r.params_label

    result = []
    for config, stats in config_stats.items():
        n = stats["n"]
        result.append({
            "config": config,
            "model": stats["model"],
            "agent": stats["agent"],
            "params_label": stats["params_label"],
            "em": stats["em"] / n,
            "ex": stats["ex"] / n,
            "n": n,
        })

    return sorted(result, key=lambda x: x["ex"], reverse=True)


def error_quadrants(results: list[EvaluationResult]) -> list[dict]:
    """Per config: count+% of EM_and_EX, EM_only, EX_only, neither."""
    if not results:
        return []

    config_quadrants = defaultdict(
        lambda: {
            "em_and_ex": 0,
            "em_only": 0,
            "ex_only": 0,
            "neither": 0,
            "n": 0,
            "model": None,
            "agent": None,
            "params_label": None,
        }
    )

    for r in results:
        config_key = f"{r.model}|{r.agent}|{r.params_label}"
        quad = config_quadrants[config_key]
        quad["n"] += 1
        quad["model"] = r.model
        quad["agent"] = r.agent
        quad["params_label"] = r.params_label

        if r.exact_match and r.execution_match:
            quad["em_and_ex"] += 1
        elif r.exact_match:
            quad["em_only"] += 1
        elif r.execution_match:
            quad["ex_only"] += 1
        else:
            quad["neither"] += 1

    result = []
    for config, quad in config_quadrants.items():
        n = quad["n"]
        result.append({
            "config": config,
            "em_and_ex": quad["em_and_ex"],
            "em_and_ex_pct": quad["em_and_ex"] / n,
            "em_only": quad["em_only"],
            "em_only_pct": quad["em_only"] / n,
            "ex_only": quad["ex_only"],
            "ex_only_pct": quad["ex_only"] / n,
            "neither": quad["neither"],
            "neither_pct": quad["neither"] / n,
            "n": n,
        })

    return result


def plot_config_ranking(
    data: list[dict],
    output_dir: str,
) -> str:
    """Bar chart of EX% per config. Returns the saved file path."""
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        raise ImportError(
            "matplotlib is required for plotting. "
            "Install with: uv add matplotlib"
        )

    if not data:
        raise ValueError("No data to plot")

    from pathlib import Path

    configs = [d["config"] for d in data]
    ex_scores = [d["ex"] * 100 for d in data]

    fig, ax = plt.subplots(figsize=(12, 6))
    ax.bar(range(len(configs)), ex_scores)
    ax.set_xlabel("Config (model|agent|params)")
    ax.set_ylabel("EX% (Execution Match %)")
    ax.set_title("Config Ranking by Execution Match")
    ax.set_xticks(range(len(configs)))
    ax.set_xticklabels(configs, rotation=45, ha="right")
    fig.tight_layout()

    output_path = Path(output_dir) / "config_ranking.png"
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=100)
    plt.close(fig)

    return str(output_path)


def plot_model_agent_heatmap(
    results: list[EvaluationResult],
    output_dir: str,
) -> str:
    """Heatmap of EX% with model as rows and agent as columns.

    Aggregates execution_match across all params_labels for each
    model-agent pair.
    """
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        raise ImportError(
            "matplotlib is required for plotting. "
            "Install with: uv add matplotlib"
        )

    if not results:
        raise ValueError("No data to plot")

    from pathlib import Path
    import math

    # Aggregate EX% by (model, agent) pair across all params_labels
    stats: dict[tuple, list] = {}
    for r in results:
        key = (r.model, r.agent)
        stats.setdefault(key, []).append(r.execution_match)

    models = sorted({r.model for r in results})
    agents = sorted({r.agent for r in results})
    m_idx = {m: i for i, m in enumerate(models)}
    a_idx = {a: i for i, a in enumerate(agents)}

    heatmap = [[float("nan")] * len(agents) for _ in range(len(models))]
    for (model, agent), matches in stats.items():
        heatmap[m_idx[model]][a_idx[agent]] = sum(matches) / len(matches) * 100

    fig, ax = plt.subplots(figsize=(10, 6))
    im = ax.imshow(heatmap, cmap="RdYlGn", aspect="auto", vmin=0, vmax=100)

    ax.set_xticks(range(len(agents)))
    ax.set_yticks(range(len(models)))
    ax.set_xticklabels(agents, rotation=45, ha="right")
    ax.set_yticklabels(models)
    ax.set_xlabel("Agent")
    ax.set_ylabel("Model")
    ax.set_title("Model vs Agent: Execution Match %")

    cbar = plt.colorbar(im, ax=ax)
    cbar.set_label("EX%")

    for i in range(len(models)):
        for j in range(len(agents)):
            val = heatmap[i][j]
            if not math.isnan(val):
                ax.text(
                    j,
                    i,
                    f"{val:.0f}",
                    ha="center",
                    va="center",
                    color="black",
                )

    fig.tight_layout()

    output_path = Path(output_dir) / "model_agent_heatmap.png"
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=100)
    plt.close(fig)

    return str(output_path)
