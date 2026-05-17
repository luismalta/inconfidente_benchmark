"""Console output for benchmark results."""

import sys
from pathlib import Path


def _fmt_metrics(m: dict) -> str:
    """Ranking line: EX-first, with VES and null-rate."""
    null_rate = m.get("null_rate", 0.0)
    return (
        f"EX={m['execution_accuracy_score']:.2%} "
        f"VES={m.get('ves_score', 0.0):.2f} "
        f"null={null_rate:.2%}"
    )


def _fmt_em_diagnostic(m: dict) -> str:
    return f"EM={m['exact_match_score']:.2%}"


def _build_summary(report_data: dict) -> str:
    """Build a formatted benchmark summary string."""
    metrics = report_data["overall_metrics"]
    lines: list[str] = []

    lines.append("\n" + "=" * 60)
    lines.append("BENCHMARK RESULTS SUMMARY")
    lines.append("=" * 60)
    lines.append(f"Total Cases: {metrics['total_cases']}")
    lines.append(
        f"Execution Match (EX): {metrics['execution_accuracy_score']:.2%}"
    )
    lines.append(
        f"Valid Efficiency Score (VES): {metrics.get('ves_score', 0.0):.2f}"
    )
    lines.append(f"Null rate: {metrics.get('null_rate', 0.0):.2%}")

    parse_counts = report_data.get("metadata", {}).get("parse_failure_counts")
    if parse_counts:
        nonzero = {k: v for k, v in parse_counts.items() if v}
        if nonzero:
            lines.append(
                "sqlglot parse failures: "
                + ", ".join(f"{k}={v}" for k, v in nonzero.items())
            )

    if metrics["metrics_by_level"]:
        lines.append("\nBy Difficulty Level:")
        for level, lm in metrics["metrics_by_level"].items():
            lines.append(f"  {level}: {_fmt_metrics(lm)}")

    if report_data.get("metrics_by_model"):
        lines.append("\n" + "-" * 60)
        lines.append("BY MODEL:")
        for model, m in report_data["metrics_by_model"].items():
            lines.append(f"  {model}: {_fmt_metrics(m)}")

    if report_data.get("metrics_by_agent"):
        lines.append("\n" + "-" * 60)
        lines.append("BY AGENT:")
        for agent, m in report_data["metrics_by_agent"].items():
            lines.append(f"  {agent}: {_fmt_metrics(m)}")

    if report_data.get("metrics_by_combination"):
        lines.append("\n" + "-" * 60)
        lines.append("BY MODEL + AGENT + PARAMS:")
        for combo, m in report_data["metrics_by_combination"].items():
            lines.append(f"  {combo}: {_fmt_metrics(m)}")

    excluded = report_data.get("excluded_configurations") or {}
    if excluded:
        threshold = report_data.get("metadata", {}).get(
            "null_rate_exclusion_threshold", 0.5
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
            "DIAGNOSTIC EM (structural overlap; do not use for ranking):"
        )
        for combo, m in report_data["metrics_by_combination"].items():
            lines.append(f"  {combo}: {_fmt_em_diagnostic(m)}")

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
        Path(file).parent.mkdir(parents=True, exist_ok=True)
        with open(file, "a", encoding="utf-8") as f:
            f.write(text)


def _rich_table(title: str, columns: list[tuple]):
    """Create a Rich Table with the given columns.

    columns: list of (header, style, justify)
    """
    from rich.table import Table

    table = Table(title=title)
    for header, style, justify in columns:
        table.add_column(header, style=style, justify=justify)
    return table


def _pivot_table(
    console,
    data: list[dict],
    row_key: str,
    col_key: str,
    metric: str,
    title: str,
    col_order: list[str] | None = None,
) -> None:
    """Print a pivot Rich table (row_key × col_key → metric%)."""
    from rich.table import Table

    if not data:
        return

    rows_vals = list({d[row_key] for d in data})
    rows_vals.sort()

    if col_order:
        cols_vals = [
            c for c in col_order if any(d[col_key] == c for d in data)
        ]
        extras = sorted({d[col_key] for d in data} - set(col_order))
        cols_vals = cols_vals + extras
    else:
        cols_vals = sorted({d[col_key] for d in data})

    lookup = {(d[row_key], d[col_key]): d[metric] for d in data}

    table = Table(title=title)
    table.add_column(row_key.replace("_", " ").title(), style="cyan")
    for col in cols_vals:
        table.add_column(col, justify="right")
    table.add_column("N total", justify="right")

    n_by_row: dict[str, int] = {}
    for d in data:
        rk = d[row_key]
        n_by_row[rk] = n_by_row.get(rk, 0) + d.get("n", 0)

    for row in rows_vals:
        cells = [row]
        for col in cols_vals:
            val = lookup.get((row, col))
            cells.append(f"{val:.0%}" if val is not None else "-")
        cells.append(str(n_by_row.get(row, "")))
        table.add_row(*cells)

    console.print(table)


def print_analysis(results, plots=False, output_dir=None):
    """Print detailed analysis of benchmark results.

    Parameters
    ----------
    results:
        List of EvaluationResult objects.
    plots:
        If True, generate and save matplotlib plots.
    output_dir:
        Directory for saving plots. Defaults to ".".
    """
    from text_to_sql_benchmark.reporting.analysis import (
        by_model,
        by_agent,
        by_difficulty,
        by_config,
        by_model_difficulty,
        by_persona,
        by_persona_difficulty,
        by_phrasing_style,
        by_phrasing_style_difficulty,
        by_sql_feature,
        by_table,
        by_table_difficulty,
        generate_all_plots,
    )

    try:
        from rich.console import Console
        from rich.table import Table  # noqa: F401
    except ImportError:
        raise ImportError(
            "rich is required for print_analysis. Install with: uv add rich"
        )

    if output_dir is None:
        output_dir = "."

    console = Console()

    if not results:
        console.print("[yellow]No results to analyze.[/yellow]")
        return

    # ------------------------------------------------------------------ #
    # By Model
    # ------------------------------------------------------------------ #
    model_data = by_model(results)
    table = _rich_table(
        "Model Performance",
        [
            ("Model", "cyan", "left"),
            ("EM%", None, "right"),
            ("EX%", None, "right"),
            ("N", None, "right"),
        ],
    )
    for row in model_data:
        table.add_row(
            row["model"],
            f"{row['em']:.1%}",
            f"{row['ex']:.1%}",
            str(row["n"]),
        )
    console.print(table)

    # ------------------------------------------------------------------ #
    # By Agent
    # ------------------------------------------------------------------ #
    agent_data = by_agent(results)
    table = _rich_table(
        "Agent Performance",
        [
            ("Agent", "cyan", "left"),
            ("EM%", None, "right"),
            ("EX%", None, "right"),
            ("N", None, "right"),
        ],
    )
    for row in agent_data:
        table.add_row(
            row["agent"],
            f"{row['em']:.1%}",
            f"{row['ex']:.1%}",
            str(row["n"]),
        )
    console.print(table)

    # ------------------------------------------------------------------ #
    # By Difficulty
    # ------------------------------------------------------------------ #
    difficulty_data = by_difficulty(results)
    table = _rich_table(
        "Difficulty Level Performance",
        [
            ("Level", "cyan", "left"),
            ("EM%", None, "right"),
            ("EX%", None, "right"),
            ("N", None, "right"),
        ],
    )
    for row in difficulty_data:
        table.add_row(
            row["level"],
            f"{row['em']:.1%}",
            f"{row['ex']:.1%}",
            str(row["n"]),
        )
    console.print(table)

    # ------------------------------------------------------------------ #
    # By Config (ranking)
    # ------------------------------------------------------------------ #
    config_data = by_config(results)
    table = _rich_table(
        "Configuration Ranking by EX%",
        [
            ("Config", "cyan", "left"),
            ("EM%", None, "right"),
            ("EX%", None, "right"),
            ("N", None, "right"),
        ],
    )
    for row in config_data:
        table.add_row(
            row["config"],
            f"{row['em']:.1%}",
            f"{row['ex']:.1%}",
            str(row["n"]),
        )
    console.print(table)

    # ------------------------------------------------------------------ #
    # Model × Difficulty (pivot)
    # ------------------------------------------------------------------ #
    _pivot_table(
        console,
        by_model_difficulty(results),
        "model",
        "level",
        "ex",
        "EX% — Model × Difficulty",
        col_order=["Easy", "Medium", "Hard"],
    )

    # ------------------------------------------------------------------ #
    # By Persona
    # ------------------------------------------------------------------ #
    persona_data = by_persona(results)
    if persona_data:
        table = _rich_table(
            "Persona Performance",
            [
                ("Persona", "cyan", "left"),
                ("EM%", None, "right"),
                ("EX%", None, "right"),
                ("N", None, "right"),
            ],
        )
        for row in persona_data:
            table.add_row(
                row["persona"],
                f"{row['em']:.1%}",
                f"{row['ex']:.1%}",
                str(row["n"]),
            )
        console.print(table)

        # Persona × Difficulty (pivot)
        _pivot_table(
            console,
            by_persona_difficulty(results),
            "persona",
            "level",
            "ex",
            "EX% — Persona × Difficulty",
            col_order=["Easy", "Medium", "Hard"],
        )

    # ------------------------------------------------------------------ #
    # By Phrasing Style
    # ------------------------------------------------------------------ #
    phrasing_data = by_phrasing_style(results)
    if phrasing_data:
        table = _rich_table(
            "Phrasing Style Performance",
            [
                ("Phrasing Style", "cyan", "left"),
                ("EM%", None, "right"),
                ("EX%", None, "right"),
                ("N", None, "right"),
            ],
        )
        for row in phrasing_data:
            table.add_row(
                row["phrasing_style"],
                f"{row['em']:.1%}",
                f"{row['ex']:.1%}",
                str(row["n"]),
            )
        console.print(table)

        # Phrasing Style × Difficulty (pivot)
        _pivot_table(
            console,
            by_phrasing_style_difficulty(results),
            "phrasing_style",
            "level",
            "ex",
            "EX% — Phrasing Style × Difficulty",
            col_order=["Easy", "Medium", "Hard"],
        )

    # ------------------------------------------------------------------ #
    # By SQL Feature
    # ------------------------------------------------------------------ #
    feature_data = by_sql_feature(results)
    if feature_data:
        table = _rich_table(
            "SQL Feature Performance (sorted by EX%)",
            [
                ("Feature", "cyan", "left"),
                ("EM%", None, "right"),
                ("EX%", None, "right"),
                ("N", None, "right"),
            ],
        )
        for row in feature_data:
            table.add_row(
                row["feature"],
                f"{row['em']:.1%}",
                f"{row['ex']:.1%}",
                str(row["n"]),
            )
        console.print(table)

    # ------------------------------------------------------------------ #
    # By Table
    # ------------------------------------------------------------------ #
    table_data = by_table(results)
    if table_data:
        tbl = _rich_table(
            "Table Performance (sorted by EX%)",
            [
                ("Table", "cyan", "left"),
                ("EM%", None, "right"),
                ("EX%", None, "right"),
                ("N", None, "right"),
            ],
        )
        for row in table_data:
            tbl.add_row(
                row["table"],
                f"{row['em']:.1%}",
                f"{row['ex']:.1%}",
                str(row["n"]),
            )
        console.print(tbl)

        # Table × Difficulty (pivot)
        _pivot_table(
            console,
            by_table_difficulty(results),
            "table",
            "level",
            "ex",
            "EX% — Table × Difficulty",
            col_order=["Easy", "Medium", "Hard"],
        )

    # ------------------------------------------------------------------ #
    # Plots
    # ------------------------------------------------------------------ #
    if plots:
        console.print("\n[bold]Generating plots...[/bold]")
        saved = generate_all_plots(results, output_dir)
        for path in saved:
            console.print(f"[green]Plot saved: {path}[/green]")
        if not saved:
            console.print(
                "[yellow]No plots generated "
                "(matplotlib may not be installed).[/yellow]"
            )
