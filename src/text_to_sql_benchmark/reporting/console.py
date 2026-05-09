"""Console output for benchmark results."""

import sys
from pathlib import Path


def _fmt_metrics(m: dict) -> str:
    """Ranking line: EX-first, with VES and null-rate.

    EM is intentionally omitted from the ranking — see the
    diagnostic block printed separately. EM remains insensitive
    to semantically equivalent SQL rewrites (subquery vs CTE,
    JOIN vs implicit cross join, etc.).
    """
    null_rate = m.get("null_rate", 0.0)
    return (
        f"EX={m['execution_accuracy_score']:.2%} "
        f"VES={m.get('ves_score', 0.0):.2%} "
        f"RowF1={m.get('row_f1_score', 0.0):.2%} "
        f"null={null_rate:.2%}"
    )


def _fmt_em_diagnostic(m: dict) -> str:
    return (
        f"EM={m['exact_match_score']:.2%} "
        f"CompF1={m.get('component_f1_score', 0.0):.2%}"
    )


def _build_summary(report_data: dict) -> str:
    """Build a formatted benchmark summary string."""
    metrics = report_data["overall_metrics"]
    lines: list[str] = []

    lines.append("\n" + "=" * 60)
    lines.append("BENCHMARK RESULTS SUMMARY")
    lines.append("=" * 60)
    lines.append(f"Total Cases: {metrics['total_cases']}")
    lines.append(
        f"Execution Match (EX): "
        f"{metrics['execution_accuracy_score']:.2%}"
    )
    lines.append(
        f"Valid Efficiency Score (VES): "
        f"{metrics.get('ves_score', 0.0):.2%}"
    )
    lines.append(
        "Component F1: "
        f"{metrics.get('component_f1_score', 0.0):.2%}"
    )
    lines.append(
        f"Row F1: "
        f"{metrics.get('row_f1_score', 0.0):.2%}"
    )
    lines.append(
        f"Null rate: {metrics.get('null_rate', 0.0):.2%}"
    )

    parse_counts = (
        report_data.get("metadata", {})
        .get("parse_failure_counts")
    )
    if parse_counts:
        nonzero = {
            k: v for k, v in parse_counts.items()
            if v
        }
        if nonzero:
            lines.append(
                "sqlglot parse failures: " + ", ".join(
                    f"{k}={v}" for k, v in nonzero.items()
                )
            )

    if metrics["metrics_by_level"]:
        lines.append("\nBy Difficulty Level:")
        for level, lm in (
            metrics["metrics_by_level"].items()
        ):
            lines.append(
                f"  {level}: {_fmt_metrics(lm)}"
            )

    if report_data.get("metrics_by_model"):
        lines.append("\n" + "-" * 60)
        lines.append("BY MODEL:")
        for model, m in (
            report_data["metrics_by_model"].items()
        ):
            lines.append(
                f"  {model}: {_fmt_metrics(m)}"
            )

    if report_data.get("metrics_by_agent"):
        lines.append("\n" + "-" * 60)
        lines.append("BY AGENT:")
        for agent, m in (
            report_data["metrics_by_agent"].items()
        ):
            lines.append(
                f"  {agent}: {_fmt_metrics(m)}"
            )

    if report_data.get("metrics_by_combination"):
        lines.append("\n" + "-" * 60)
        lines.append("BY MODEL + AGENT + PARAMS:")
        for combo, m in (
            report_data[
                "metrics_by_combination"
            ].items()
        ):
            lines.append(
                f"  {combo}: {_fmt_metrics(m)}"
            )

    excluded = report_data.get("excluded_configurations") or {}
    if excluded:
        threshold = (
            report_data.get("metadata", {})
            .get("null_rate_exclusion_threshold", 0.5)
        )
        lines.append("\n" + "-" * 60)
        lines.append(
            "EXCLUDED CONFIGURATIONS "
            f"(null_rate >= {threshold:.0%}, not aggregated):"
        )
        for combo, info in excluded.items():
            lines.append(
                f"  {combo}: "
                f"null={info['null_rate']:.2%} "
                f"({info['null_count']}/{info['total_cases']})"
            )
        filtered = report_data.get("overall_metrics_filtered")
        if filtered:
            lines.append(
                "  filtered overall EX (configs above kept): "
                f"{filtered['execution_accuracy_score']:.2%}"
            )

    if report_data.get("metrics_by_combination"):
        lines.append("\n" + "-" * 60)
        lines.append(
            "DIAGNOSTIC EM "
            "(structural overlap; do not use for ranking):"
        )
        for combo, m in (
            report_data["metrics_by_combination"].items()
        ):
            lines.append(
                f"  {combo}: {_fmt_em_diagnostic(m)}"
            )

    lines.append("=" * 60 + "\n")
    return "\n".join(lines)


def print_summary(
    report_data: dict,
    file: str | None = None,
):
    """Print a formatted benchmark summary.

    Parameters
    ----------
    report_data:
        The report dictionary produced by the benchmark.
    file:
        Optional file path. When provided, the summary
        is appended to this file instead of printed to
        stdout.
    """
    text = _build_summary(report_data)
    if file is None:
        sys.stdout.write(text)
    else:
        Path(file).parent.mkdir(
            parents=True, exist_ok=True
        )
        with open(file, "a", encoding="utf-8") as f:
            f.write(text)


def print_analysis(results, plots=False, output_dir=None):
    """Print detailed analysis of benchmark results.

    Parameters
    ----------
    results:
        List of EvaluationResult objects.
    plots:
        If True, generate and save matplotlib plots
        (config_ranking.png and model_agent_heatmap.png).
    output_dir:
        Directory for saving plots. Defaults to ".".
    """
    from text_to_sql_benchmark.reporting.analysis import (
        by_model,
        by_agent,
        by_difficulty,
        by_config,
        error_quadrants,
        plot_config_ranking,
        plot_model_agent_heatmap,
    )

    try:
        from rich.console import Console
        from rich.table import Table
    except ImportError:
        raise ImportError(
            "rich is required for print_analysis. "
            "Install with: uv add rich"
        )

    if output_dir is None:
        output_dir = "."

    console = Console()

    if not results:
        console.print("[yellow]No results to analyze.[/yellow]")
        return

    # By Model Table
    console.print("\n[bold]By Model[/bold]")
    model_data = by_model(results)
    table = Table(title="Model Performance")
    table.add_column("Model", style="cyan")
    table.add_column("EM%", justify="right")
    table.add_column("EX%", justify="right")
    table.add_column("N", justify="right")
    for row in model_data:
        table.add_row(
            row["model"],
            f"{row['em']:.1%}",
            f"{row['ex']:.1%}",
            str(row["n"]),
        )
    console.print(table)

    # By Agent Table
    console.print("\n[bold]By Agent[/bold]")
    agent_data = by_agent(results)
    table = Table(title="Agent Performance")
    table.add_column("Agent", style="cyan")
    table.add_column("EM%", justify="right")
    table.add_column("EX%", justify="right")
    table.add_column("N", justify="right")
    for row in agent_data:
        table.add_row(
            row["agent"],
            f"{row['em']:.1%}",
            f"{row['ex']:.1%}",
            str(row["n"]),
        )
    console.print(table)

    # By Difficulty Table
    console.print("\n[bold]By Difficulty[/bold]")
    difficulty_data = by_difficulty(results)
    table = Table(title="Difficulty Level Performance")
    table.add_column("Level", style="cyan")
    table.add_column("EM%", justify="right")
    table.add_column("EX%", justify="right")
    table.add_column("N", justify="right")
    for row in difficulty_data:
        table.add_row(
            row["level"],
            f"{row['em']:.1%}",
            f"{row['ex']:.1%}",
            str(row["n"]),
        )
    console.print(table)

    # By Config (Ranking) Table
    console.print("\n[bold]By Config (Ranking)[/bold]")
    config_data = by_config(results)
    table = Table(title="Configuration Ranking by EX%")
    table.add_column("Config", style="cyan")
    table.add_column("EM%", justify="right")
    table.add_column("EX%", justify="right")
    table.add_column("N", justify="right")
    for row in config_data:
        table.add_row(
            row["config"],
            f"{row['em']:.1%}",
            f"{row['ex']:.1%}",
            str(row["n"]),
        )
    console.print(table)

    # Error Quadrants Table
    console.print("\n[bold]Error Quadrants[/bold]")
    quadrants_data = error_quadrants(results)
    table = Table(
        title="Error Quadrants per Configuration"
    )
    table.add_column("Config", style="cyan")
    table.add_column("EM+EX", justify="right")
    table.add_column("EM-only", justify="right")
    table.add_column("EX-only", justify="right")
    table.add_column("Neither", justify="right")
    for row in quadrants_data:
        em_and_ex_str = (
            f"{row['em_and_ex']} ({row['em_and_ex_pct']:.1%})"
        )
        em_only_str = (
            f"{row['em_only']} ({row['em_only_pct']:.1%})"
        )
        ex_only_str = (
            f"{row['ex_only']} ({row['ex_only_pct']:.1%})"
        )
        neither_str = (
            f"{row['neither']} ({row['neither_pct']:.1%})"
        )
        table.add_row(
            row["config"],
            em_and_ex_str,
            em_only_str,
            ex_only_str,
            neither_str,
        )
    console.print(table)

    # Generate plots if requested
    if plots:
        console.print("\n[bold]Generating plots...[/bold]")
        try:
            plot_path = plot_config_ranking(
                config_data, output_dir
            )
            console.print(
                f"[green]Config ranking plot saved to: "
                f"{plot_path}[/green]"
            )
        except (ImportError, ValueError) as e:
            console.print(
                f"[red]Failed to generate config ranking "
                f"plot: {e}[/red]"
            )

        try:
            plot_path = plot_model_agent_heatmap(
                results, output_dir
            )
            console.print(
                f"[green]Model-agent heatmap saved to: "
                f"{plot_path}[/green]"
            )
        except (ImportError, ValueError) as e:
            console.print(
                f"[red]Failed to generate model-agent "
                f"heatmap: {e}[/red]"
            )
