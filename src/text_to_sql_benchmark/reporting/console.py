"""Console output for benchmark results."""


def print_summary(report_data: dict):
    """Print a formatted benchmark summary."""
    metrics = report_data["overall_metrics"]

    print("\n" + "=" * 60)
    print("BENCHMARK RESULTS SUMMARY")
    print("=" * 60)
    print(f"Total Cases: {metrics['total_cases']}")
    print(
        f"Exact Match (EM): "
        f"{metrics['exact_match_score']:.2%}"
    )
    print(
        f"Execution Match (EX): "
        f"{metrics['execution_accuracy_score']:.2%}"
    )

    if metrics["metrics_by_level"]:
        print("\nBy Difficulty Level:")
        for level, lm in (
            metrics["metrics_by_level"].items()
        ):
            print(f"  {level}:")
            print(
                f"    EM: "
                f"{lm['exact_match_score']:.2%}"
            )
            print(
                f"    EX: "
                f"{lm['execution_accuracy_score']:.2%}"
            )

    if report_data.get("metrics_by_model"):
        print("\n" + "-" * 60)
        print("BY MODEL:")
        for model, m in (
            report_data["metrics_by_model"].items()
        ):
            print(
                f"  {model}: "
                f"EM={m['exact_match_score']:.2%} "
                f"EX={m['execution_accuracy_score']:.2%}"
            )

    if report_data.get("metrics_by_agent"):
        print("\n" + "-" * 60)
        print("BY AGENT:")
        for agent, m in (
            report_data["metrics_by_agent"].items()
        ):
            print(
                f"  {agent}: "
                f"EM={m['exact_match_score']:.2%} "
                f"EX={m['execution_accuracy_score']:.2%}"
            )

    if report_data.get("metrics_by_combination"):
        print("\n" + "-" * 60)
        print("BY MODEL + AGENT:")
        for combo, m in (
            report_data[
                "metrics_by_combination"
            ].items()
        ):
            print(
                f"  {combo}: "
                f"EM={m['exact_match_score']:.2%} "
                f"EX={m['execution_accuracy_score']:.2%}"
            )

    print("=" * 60 + "\n")
