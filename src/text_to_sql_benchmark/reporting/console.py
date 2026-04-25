"""Console output for benchmark results."""

import sys
from pathlib import Path


def _fmt_metrics(m: dict) -> str:
    """Format the four scalar scores for one metrics dict."""
    return (
        f"EM={m['exact_match_score']:.2%} "
        f"EX={m['execution_accuracy_score']:.2%} "
        f"CompF1={m.get('component_f1_score', 0.0):.2%} "
        f"RowF1={m.get('row_f1_score', 0.0):.2%}"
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
        f"Exact Match (EM): "
        f"{metrics['exact_match_score']:.2%}"
    )
    lines.append(
        f"Execution Match (EX): "
        f"{metrics['execution_accuracy_score']:.2%}"
    )
    lines.append(
        "Component F1: "
        f"{metrics.get('component_f1_score', 0.0):.2%}"
    )
    lines.append(
        f"Row F1: "
        f"{metrics.get('row_f1_score', 0.0):.2%}"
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
