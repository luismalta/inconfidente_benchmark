"""Console output for benchmark results."""

import sys
from pathlib import Path


class _MdWriter:
    """Accumulates Markdown content and writes to a file at the end."""

    def __init__(self) -> None:
        self._lines: list[str] = []

    def h1(self, text: str) -> None:
        self._lines += [f"# {text}", ""]

    def h2(self, text: str) -> None:
        self._lines += ["", f"## {text}", ""]

    def text(self, text: str) -> None:
        self._lines += [text, ""]

    def table(
        self, title: str, headers: list[str], rows: list[list]
    ) -> None:
        self._lines += ["", f"### {title}", ""]
        if not rows:
            return
        n = len(headers)
        str_rows = [[str(c) for c in r] for r in rows]
        widths = [
            max(len(headers[i]), max(len(r[i]) for r in str_rows))
            for i in range(n)
        ]

        def _row(cells: list[str]) -> str:
            return (
                "| "
                + " | ".join(
                    cells[i].ljust(widths[i]) for i in range(n)
                )
                + " |"
            )

        self._lines.append(_row(headers))
        self._lines.append(
            "| " + " | ".join("-" * w for w in widths) + " |"
        )
        for r in str_rows:
            self._lines.append(_row(r))
        self._lines.append("")

    def save(self, path: str) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(self._lines) + "\n")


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


def _md_pivot_table(
    mw: "_MdWriter | None",
    data: list[dict],
    row_key: str,
    col_key: str,
    metric: str,
    title: str,
    col_order: list[str] | None = None,
) -> None:
    """Write a pivot table to a _MdWriter (no-op when mw is None)."""
    if not data or mw is None:
        return

    rows_vals = sorted({d[row_key] for d in data})
    if col_order:
        cols_vals = [
            c for c in col_order if any(d[col_key] == c for d in data)
        ]
        extras = sorted({d[col_key] for d in data} - set(col_order))
        cols_vals = cols_vals + extras
    else:
        cols_vals = sorted({d[col_key] for d in data})

    lookup = {(d[row_key], d[col_key]): d[metric] for d in data}
    n_by_row: dict[str, int] = {}
    for d in data:
        rk = d[row_key]
        n_by_row[rk] = n_by_row.get(rk, 0) + d.get("n", 0)

    headers = (
        [row_key.replace("_", " ").title()] + cols_vals + ["N total"]
    )
    md_rows = []
    for row in rows_vals:
        cells = [row]
        for col in cols_vals:
            val = lookup.get((row, col))
            cells.append(f"{val:.0%}" if val is not None else "-")
        cells.append(str(n_by_row.get(row, "")))
        md_rows.append(cells)

    mw.table(title, headers, md_rows)


def print_analysis(results, plots=False, output_dir=None, md_path=None):
    """Print detailed analysis of benchmark results.

    Parameters
    ----------
    results:
        List of EvaluationResult objects.
    plots:
        If True, generate and save matplotlib plots.
    output_dir:
        Directory for saving plots. Defaults to ".".
    md_path:
        Path for the Markdown report file. Pass None to skip.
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
    mw = _MdWriter() if md_path else None

    if not results:
        console.print("[yellow]No results to analyze.[/yellow]")
        return

    if mw:
        mw.h1("Benchmark Analysis")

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
    if mw:
        mw.table(
            "Model Performance",
            ["Model", "EM%", "EX%", "N"],
            [
                [
                    row["model"],
                    f"{row['em']:.1%}",
                    f"{row['ex']:.1%}",
                    str(row["n"]),
                ]
                for row in model_data
            ],
        )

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
    if mw:
        mw.table(
            "Agent Performance",
            ["Agent", "EM%", "EX%", "N"],
            [
                [
                    row["agent"],
                    f"{row['em']:.1%}",
                    f"{row['ex']:.1%}",
                    str(row["n"]),
                ]
                for row in agent_data
            ],
        )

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
    if mw:
        mw.table(
            "Difficulty Level Performance",
            ["Level", "EM%", "EX%", "N"],
            [
                [
                    row["level"],
                    f"{row['em']:.1%}",
                    f"{row['ex']:.1%}",
                    str(row["n"]),
                ]
                for row in difficulty_data
            ],
        )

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
    if mw:
        mw.table(
            "Configuration Ranking by EX%",
            ["Config", "EM%", "EX%", "N"],
            [
                [
                    row["config"],
                    f"{row['em']:.1%}",
                    f"{row['ex']:.1%}",
                    str(row["n"]),
                ]
                for row in config_data
            ],
        )

    # ------------------------------------------------------------------ #
    # Model × Difficulty (pivot)
    # ------------------------------------------------------------------ #
    _md_data = by_model_difficulty(results)
    _pivot_table(
        console,
        _md_data,
        "model",
        "level",
        "ex",
        "EX% — Model × Difficulty",
        col_order=["Easy", "Medium", "Hard"],
    )
    _md_pivot_table(
        mw,
        _md_data,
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
        if mw:
            mw.table(
                "Persona Performance",
                ["Persona", "EM%", "EX%", "N"],
                [
                    [
                        row["persona"],
                        f"{row['em']:.1%}",
                        f"{row['ex']:.1%}",
                        str(row["n"]),
                    ]
                    for row in persona_data
                ],
            )

        # Persona × Difficulty (pivot)
        _pd_data = by_persona_difficulty(results)
        _pivot_table(
            console,
            _pd_data,
            "persona",
            "level",
            "ex",
            "EX% — Persona × Difficulty",
            col_order=["Easy", "Medium", "Hard"],
        )
        _md_pivot_table(
            mw,
            _pd_data,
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
        if mw:
            mw.table(
                "Phrasing Style Performance",
                ["Phrasing Style", "EM%", "EX%", "N"],
                [
                    [
                        row["phrasing_style"],
                        f"{row['em']:.1%}",
                        f"{row['ex']:.1%}",
                        str(row["n"]),
                    ]
                    for row in phrasing_data
                ],
            )

        # Phrasing Style × Difficulty (pivot)
        _ps_data = by_phrasing_style_difficulty(results)
        _pivot_table(
            console,
            _ps_data,
            "phrasing_style",
            "level",
            "ex",
            "EX% — Phrasing Style × Difficulty",
            col_order=["Easy", "Medium", "Hard"],
        )
        _md_pivot_table(
            mw,
            _ps_data,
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
        if mw:
            mw.table(
                "SQL Feature Performance (sorted by EX%)",
                ["Feature", "EM%", "EX%", "N"],
                [
                    [
                        row["feature"],
                        f"{row['em']:.1%}",
                        f"{row['ex']:.1%}",
                        str(row["n"]),
                    ]
                    for row in feature_data
                ],
            )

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
        if mw:
            mw.table(
                "Table Performance (sorted by EX%)",
                ["Table", "EM%", "EX%", "N"],
                [
                    [
                        row["table"],
                        f"{row['em']:.1%}",
                        f"{row['ex']:.1%}",
                        str(row["n"]),
                    ]
                    for row in table_data
                ],
            )

        # Table × Difficulty (pivot)
        _td_data = by_table_difficulty(results)
        _pivot_table(
            console,
            _td_data,
            "table",
            "level",
            "ex",
            "EX% — Table × Difficulty",
            col_order=["Easy", "Medium", "Hard"],
        )
        _md_pivot_table(
            mw,
            _td_data,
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

    if mw and md_path:
        mw.save(md_path)
        console.print(f"[green]Analysis saved to: {md_path}[/green]")


def print_error_analysis(
    results, plots=False, output_dir=None, md_path=None
):
    """Print structured error analysis separate from standard analysis.

    Sections:
    1. Overall error taxonomy
    2. Infrastructure failures (null_sql)
    3. Execution failures (exec_error)
    4. Reasoning failures
    5. Weak spot report

    Parameters
    ----------
    md_path:
        Path for the Markdown report file. Pass None to skip.
    """
    from text_to_sql_benchmark.reporting.error_analysis import (
        classify_result,
        error_taxonomy,
        by_model_error_type,
        by_agent_error_type,
        by_difficulty_error_type,
        by_sql_feature_error_type,
        by_table_error_type,
        by_persona_error_type,
        by_phrasing_style_error_type,
        weakness_report,
        generate_error_plots,
    )

    try:
        from rich.console import Console
        from rich.table import Table  # noqa: F401
    except ImportError:
        raise ImportError(
            "rich is required for print_error_analysis. "
            "Install with: uv add rich"
        )

    if output_dir is None:
        output_dir = "."

    console = Console()
    mw = _MdWriter() if md_path else None

    if not results:
        console.print("[yellow]No results to analyze.[/yellow]")
        return

    if mw:
        mw.h1("Error Analysis")

    _TYPE_LABELS = {
        "success": "[green]success[/green]",
        "null_sql": "[magenta]null_sql[/magenta]",
        "exec_error": "[red]exec_error[/red]",
        "reasoning_failure": "[yellow]reasoning_failure[/yellow]",
    }

    # ------------------------------------------------------------------ #
    # 1. Taxonomy overview
    # ------------------------------------------------------------------ #
    console.print("\n" + "=" * 60)
    console.print("[bold]ERROR ANALYSIS[/bold]")
    console.print("=" * 60)

    taxonomy = error_taxonomy(results)
    tbl = _rich_table(
        "Error Taxonomy",
        [
            ("Type", "cyan", "left"),
            ("Count", None, "right"),
            ("%", None, "right"),
        ],
    )
    for row in taxonomy:
        tbl.add_row(
            _TYPE_LABELS.get(row["type"], row["type"]),
            str(row["count"]),
            f"{row['rate']:.1%}",
        )
    console.print(tbl)
    if mw:
        mw.table(
            "Error Taxonomy",
            ["Type", "Count", "%"],
            [
                [r["type"], str(r["count"]), f"{r['rate']:.1%}"]
                for r in taxonomy
            ],
        )

    null_count = next(
        (r["count"] for r in taxonomy if r["type"] == "null_sql"), 0
    )
    exec_count = next(
        (r["count"] for r in taxonomy if r["type"] == "exec_error"), 0
    )
    reasoning_count = next(
        (
            r["count"]
            for r in taxonomy
            if r["type"] == "reasoning_failure"
        ),
        0,
    )

    # ------------------------------------------------------------------ #
    # 2. Infrastructure failures (null_sql)
    # ------------------------------------------------------------------ #
    if null_count > 0:
        console.print("\n" + "-" * 60)
        console.print(
            "[bold magenta]INFRASTRUCTURE FAILURES — null_sql[/bold magenta]"
        )
        console.print(
            "[dim]Indicates agent crash, API timeout, or tool failure "
            "(no SQL was generated).[/dim]"
        )
        if mw:
            mw.h2("Infrastructure Failures (null_sql)")
            mw.text(
                "Indicates agent crash, API timeout, or tool failure "
                "(no SQL was generated)."
            )

        model_data = by_model_error_type(results)
        _null_model = sorted(
            model_data, key=lambda x: x["null_sql_rate"], reverse=True
        )
        tbl = _rich_table(
            "null_sql Rate by Model",
            [
                ("Model", "cyan", "left"),
                ("null_sql", None, "right"),
                ("null_sql%", None, "right"),
                ("Total", None, "right"),
            ],
        )
        for row in _null_model:
            tbl.add_row(
                row["model"],
                str(row["null_sql"]),
                f"{row['null_sql_rate']:.1%}",
                str(row["total"]),
            )
        console.print(tbl)
        if mw:
            mw.table(
                "null_sql Rate by Model",
                ["Model", "null_sql", "null_sql%", "Total"],
                [
                    [
                        r["model"],
                        str(r["null_sql"]),
                        f"{r['null_sql_rate']:.1%}",
                        str(r["total"]),
                    ]
                    for r in _null_model
                ],
            )

        agent_data = by_agent_error_type(results)
        _null_agent = sorted(
            agent_data, key=lambda x: x["null_sql_rate"], reverse=True
        )
        tbl = _rich_table(
            "null_sql Rate by Agent",
            [
                ("Agent", "cyan", "left"),
                ("null_sql", None, "right"),
                ("null_sql%", None, "right"),
                ("Total", None, "right"),
            ],
        )
        for row in _null_agent:
            tbl.add_row(
                row["agent"],
                str(row["null_sql"]),
                f"{row['null_sql_rate']:.1%}",
                str(row["total"]),
            )
        console.print(tbl)
        if mw:
            mw.table(
                "null_sql Rate by Agent",
                ["Agent", "null_sql", "null_sql%", "Total"],
                [
                    [
                        r["agent"],
                        str(r["null_sql"]),
                        f"{r['null_sql_rate']:.1%}",
                        str(r["total"]),
                    ]
                    for r in _null_agent
                ],
            )

        diff_data = by_difficulty_error_type(results)
        tbl = _rich_table(
            "null_sql Rate by Difficulty",
            [
                ("Level", "cyan", "left"),
                ("null_sql%", None, "right"),
                ("Total", None, "right"),
            ],
        )
        for row in diff_data:
            tbl.add_row(
                row["level"],
                f"{row['null_sql_rate']:.1%}",
                str(row["total"]),
            )
        console.print(tbl)
        if mw:
            mw.table(
                "null_sql Rate by Difficulty",
                ["Level", "null_sql%", "Total"],
                [
                    [r["level"], f"{r['null_sql_rate']:.1%}", str(r["total"])]
                    for r in diff_data
                ],
            )

    # ------------------------------------------------------------------ #
    # 3. Execution failures (exec_error)
    # ------------------------------------------------------------------ #
    if exec_count > 0:
        console.print("\n" + "-" * 60)
        console.print(
            "[bold red]EXECUTION FAILURES — exec_error[/bold red]"
        )
        console.print(
            "[dim]SQL was generated but failed to execute "
            "(syntax error, wrong column/table).[/dim]"
        )
        if mw:
            mw.h2("Execution Failures (exec_error)")
            mw.text(
                "SQL was generated but failed to execute "
                "(syntax error, wrong column/table)."
            )

        model_data = by_model_error_type(results)
        _exec_model = sorted(
            model_data, key=lambda x: x["exec_error_rate"], reverse=True
        )
        tbl = _rich_table(
            "exec_error Rate by Model",
            [
                ("Model", "cyan", "left"),
                ("exec_error", None, "right"),
                ("exec_error%", None, "right"),
                ("Total", None, "right"),
            ],
        )
        for row in _exec_model:
            tbl.add_row(
                row["model"],
                str(row["exec_error"]),
                f"{row['exec_error_rate']:.1%}",
                str(row["total"]),
            )
        console.print(tbl)
        if mw:
            mw.table(
                "exec_error Rate by Model",
                ["Model", "exec_error", "exec_error%", "Total"],
                [
                    [
                        r["model"],
                        str(r["exec_error"]),
                        f"{r['exec_error_rate']:.1%}",
                        str(r["total"]),
                    ]
                    for r in _exec_model
                ],
            )

        feat_data = by_sql_feature_error_type(results)
        if feat_data:
            _exec_feat = sorted(
                feat_data,
                key=lambda x: x["exec_error_rate"],
                reverse=True,
            )[:15]
            tbl = _rich_table(
                "exec_error Rate by SQL Feature",
                [
                    ("SQL Feature", "cyan", "left"),
                    ("exec_error%", None, "right"),
                    ("N (fan-out)", None, "right"),
                ],
            )
            for row in _exec_feat:
                tbl.add_row(
                    row["sql_feature"],
                    f"{row['exec_error_rate']:.1%}",
                    str(row["total"]),
                )
            console.print(tbl)
            if mw:
                mw.table(
                    "exec_error Rate by SQL Feature",
                    ["SQL Feature", "exec_error%", "N (fan-out)"],
                    [
                        [
                            r["sql_feature"],
                            f"{r['exec_error_rate']:.1%}",
                            str(r["total"]),
                        ]
                        for r in _exec_feat
                    ],
                )

    # ------------------------------------------------------------------ #
    # 4. Reasoning failures
    # ------------------------------------------------------------------ #
    if reasoning_count > 0:
        console.print("\n" + "-" * 60)
        console.print(
            "[bold yellow]REASONING FAILURES[/bold yellow]"
        )
        console.print(
            "[dim]SQL executed correctly but returned the wrong result "
            "(logic gap).[/dim]"
        )
        if mw:
            mw.h2("Reasoning Failures")
            mw.text(
                "SQL executed correctly but returned the wrong result "
                "(logic gap)."
            )

        # Model × Difficulty pivot (reasoning_failure_rate)
        from collections import defaultdict as _dd

        _stats: dict = _dd(
            lambda: {"reasoning_failure": 0, "total": 0}
        )

        for r in results:
            k = (r.model, r.level)
            _stats[k]["total"] += 1
            if classify_result(r) == "reasoning_failure":
                _stats[k]["reasoning_failure"] += 1

        pivot_data = [
            {
                "model": m,
                "level": lv,
                "ex": (
                    s["reasoning_failure"] / s["total"]
                    if s["total"]
                    else 0.0
                ),
                "n": s["total"],
            }
            for (m, lv), s in _stats.items()
        ]
        _pivot_table(
            console,
            pivot_data,
            "model",
            "level",
            "ex",
            "Reasoning Failure Rate — Model × Difficulty",
            col_order=["Easy", "Medium", "Hard"],
        )
        _md_pivot_table(
            mw,
            pivot_data,
            "model",
            "level",
            "ex",
            "Reasoning Failure Rate — Model × Difficulty",
            col_order=["Easy", "Medium", "Hard"],
        )

        # By SQL feature
        feat_data = by_sql_feature_error_type(results)
        if feat_data:
            _top_feat = feat_data[:15]
            tbl = _rich_table(
                "Reasoning Failure Rate by SQL Feature (top 15)",
                [
                    ("SQL Feature", "cyan", "left"),
                    ("reasoning_failure%", None, "right"),
                    ("N (fan-out)", None, "right"),
                ],
            )
            for row in _top_feat:
                tbl.add_row(
                    row["sql_feature"],
                    f"{row['reasoning_failure_rate']:.1%}",
                    str(row["total"]),
                )
            console.print(tbl)
            if mw:
                mw.table(
                    "Reasoning Failure Rate by SQL Feature (top 15)",
                    ["SQL Feature", "reasoning_failure%", "N (fan-out)"],
                    [
                        [
                            r["sql_feature"],
                            f"{r['reasoning_failure_rate']:.1%}",
                            str(r["total"]),
                        ]
                        for r in _top_feat
                    ],
                )

        # By table
        table_data = by_table_error_type(results)
        if table_data:
            _top_table = table_data[:10]
            tbl = _rich_table(
                "Reasoning Failure Rate by Table (top 10)",
                [
                    ("Table", "cyan", "left"),
                    ("reasoning_failure%", None, "right"),
                    ("N (fan-out)", None, "right"),
                ],
            )
            for row in _top_table:
                tbl.add_row(
                    row["table"],
                    f"{row['reasoning_failure_rate']:.1%}",
                    str(row["total"]),
                )
            console.print(tbl)
            if mw:
                mw.table(
                    "Reasoning Failure Rate by Table (top 10)",
                    ["Table", "reasoning_failure%", "N (fan-out)"],
                    [
                        [
                            r["table"],
                            f"{r['reasoning_failure_rate']:.1%}",
                            str(r["total"]),
                        ]
                        for r in _top_table
                    ],
                )

        # By persona
        persona_data = by_persona_error_type(results)
        if persona_data:
            tbl = _rich_table(
                "Reasoning Failure Rate by Persona",
                [
                    ("Persona", "cyan", "left"),
                    ("reasoning_failure%", None, "right"),
                    ("N", None, "right"),
                ],
            )
            for row in persona_data:
                tbl.add_row(
                    row["persona"],
                    f"{row['reasoning_failure_rate']:.1%}",
                    str(row["total"]),
                )
            console.print(tbl)
            if mw:
                mw.table(
                    "Reasoning Failure Rate by Persona",
                    ["Persona", "reasoning_failure%", "N"],
                    [
                        [
                            r["persona"],
                            f"{r['reasoning_failure_rate']:.1%}",
                            str(r["total"]),
                        ]
                        for r in persona_data
                    ],
                )

        # By phrasing style
        phrasing_data = by_phrasing_style_error_type(results)
        if phrasing_data:
            tbl = _rich_table(
                "Reasoning Failure Rate by Phrasing Style",
                [
                    ("Phrasing Style", "cyan", "left"),
                    ("reasoning_failure%", None, "right"),
                    ("N", None, "right"),
                ],
            )
            for row in phrasing_data:
                tbl.add_row(
                    row["phrasing_style"],
                    f"{row['reasoning_failure_rate']:.1%}",
                    str(row["total"]),
                )
            console.print(tbl)
            if mw:
                mw.table(
                    "Reasoning Failure Rate by Phrasing Style",
                    ["Phrasing Style", "reasoning_failure%", "N"],
                    [
                        [
                            r["phrasing_style"],
                            f"{r['reasoning_failure_rate']:.1%}",
                            str(r["total"]),
                        ]
                        for r in phrasing_data
                    ],
                )

    # ------------------------------------------------------------------ #
    # 5. Weak spots
    # ------------------------------------------------------------------ #
    console.print("\n" + "-" * 60)
    console.print("[bold]WEAK SPOTS[/bold]")
    if mw:
        mw.h2("Weak Spots")

    report = weakness_report(results)

    if report["infrastructure_worst"]:
        tbl = _rich_table(
            "Worst Configurations (infra + exec errors)",
            [
                ("Configuration", "cyan", "left"),
                ("null_sql%", None, "right"),
                ("exec_error%", None, "right"),
                ("combined%", None, "right"),
                ("N", None, "right"),
            ],
        )
        for row in report["infrastructure_worst"]:
            tbl.add_row(
                row["combo"],
                f"{row['null_sql_rate']:.1%}",
                f"{row['exec_error_rate']:.1%}",
                f"{row['infra_total_rate']:.1%}",
                str(row["total"]),
            )
        console.print(tbl)
        if mw:
            mw.table(
                "Worst Configurations (infra + exec errors)",
                [
                    "Configuration",
                    "null_sql%",
                    "exec_error%",
                    "combined%",
                    "N",
                ],
                [
                    [
                        r["combo"],
                        f"{r['null_sql_rate']:.1%}",
                        f"{r['exec_error_rate']:.1%}",
                        f"{r['infra_total_rate']:.1%}",
                        str(r["total"]),
                    ]
                    for r in report["infrastructure_worst"]
                ],
            )

    if report["reasoning_worst"]:
        tbl = _rich_table(
            "Reasoning Worst — Model × SQL Feature (top 10)",
            [
                ("Model", "cyan", "left"),
                ("SQL Feature", None, "left"),
                ("reasoning_failure%", None, "right"),
                ("N", None, "right"),
            ],
        )
        for row in report["reasoning_worst"]:
            tbl.add_row(
                row["model"],
                row["sql_feature"],
                f"{row['reasoning_failure_rate']:.1%}",
                str(row["total"]),
            )
        console.print(tbl)
        if mw:
            mw.table(
                "Reasoning Worst — Model × SQL Feature (top 10)",
                ["Model", "SQL Feature", "reasoning_failure%", "N"],
                [
                    [
                        r["model"],
                        r["sql_feature"],
                        f"{r['reasoning_failure_rate']:.1%}",
                        str(r["total"]),
                    ]
                    for r in report["reasoning_worst"]
                ],
            )

    if report["reasoning_worst_table"]:
        tbl = _rich_table(
            "Reasoning Worst — Model × Table (top 10)",
            [
                ("Model", "cyan", "left"),
                ("Table", None, "left"),
                ("reasoning_failure%", None, "right"),
                ("N", None, "right"),
            ],
        )
        for row in report["reasoning_worst_table"]:
            tbl.add_row(
                row["model"],
                row["table"],
                f"{row['reasoning_failure_rate']:.1%}",
                str(row["total"]),
            )
        console.print(tbl)
        if mw:
            mw.table(
                "Reasoning Worst — Model × Table (top 10)",
                ["Model", "Table", "reasoning_failure%", "N"],
                [
                    [
                        r["model"],
                        r["table"],
                        f"{r['reasoning_failure_rate']:.1%}",
                        str(r["total"]),
                    ]
                    for r in report["reasoning_worst_table"]
                ],
            )

    # ------------------------------------------------------------------ #
    # Plots
    # ------------------------------------------------------------------ #
    if plots:
        console.print("\n[bold]Generating error analysis plots...[/bold]")
        saved = generate_error_plots(results, output_dir)
        for path in saved:
            console.print(f"[green]Plot saved: {path}[/green]")
        if not saved:
            console.print(
                "[yellow]No plots generated "
                "(matplotlib may not be installed).[/yellow]"
            )

    if mw and md_path:
        mw.save(md_path)
        console.print(
            f"[green]Error analysis saved to: {md_path}[/green]"
        )
