"""CLI entry point for the benchmark."""

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path


def cmd_run(args):
    """Execute the benchmark."""
    from text_to_sql_benchmark.config import (
        load_config,
    )
    from text_to_sql_benchmark.dataset import (
        load_dataset,
    )
    from text_to_sql_benchmark.db import (
        BenchmarkDBConnection,
    )
    from text_to_sql_benchmark.agents import (
        resolve_agents,
    )
    from text_to_sql_benchmark.evaluation import (
        TextToSQLBenchmark,
    )
    from text_to_sql_benchmark.reporting import (
        print_summary,
        save_results,
    )

    config = load_config(
        config_path=args.config,
        env_path=args.env,
    )

    log_path = None
    log_handler = None
    if getattr(args, "log_file", None):
        log_path = args.log_file
    elif config.save_log:
        timestamp = datetime.now().strftime(
            "%Y%m%d_%H%M%S"
        )
        results_dir = Path(config.results_dir)
        log_path = str(
            results_dir
            / f"benchmark_log_{timestamp}.log"
        )

    if log_path:
        log_handler = setup_file_logging(
            log_path,
            verbose=getattr(args, "verbose", False),
        )

    models = (
        args.models.split(",")
        if args.models
        else config.models
    )
    agent_names = (
        args.agents.split(",")
        if args.agents
        else config.agents
    )
    max_cases = (
        args.max_cases
        if args.max_cases is not None
        else config.max_cases
    )
    dataset_path = args.dataset or config.dataset_path

    test_cases = load_dataset(dataset_path)
    agent_classes = resolve_agents(agent_names)

    db = BenchmarkDBConnection(
        user=config.db.user,
        password=config.db.password,
        host=config.db.host,
        port=config.db.port,
        database=config.db.database,
    )

    benchmark = TextToSQLBenchmark(
        test_cases=test_cases,
        db_connection=db,
        models=models,
        agent_classes=agent_classes,
        agent_params=config.agent_params,
    )

    benchmark.run(max_cases=max_cases)
    report_data = benchmark.get_report_data()

    if config.print_summary:
        print_summary(report_data)

    if log_path:
        print_summary(report_data, file=log_path)
        logging.getLogger(__name__).info(
            "Execution log saved to %s", log_path
        )

    if config.save_json:
        timestamp = datetime.now().strftime(
            "%Y%m%d_%H%M%S"
        )
        results_dir = Path(config.results_dir)
        output_path = (
            results_dir
            / f"benchmark_results_{timestamp}.json"
        )
        save_results(report_data, str(output_path))

    db.close()

    if getattr(args, "analyze", False):
        from text_to_sql_benchmark.reporting import (
            print_analysis,
        )
        print_analysis(
            benchmark.results,
            plots=getattr(args, "plots", False),
            output_dir=getattr(args, "output_dir", None)
            or ".",
        )


def cmd_view(args):
    """View results from a JSON file."""
    import json
    from text_to_sql_benchmark.reporting import (
        print_summary,
    )

    path = Path(args.file)
    if not path.exists():
        print(f"File not found: {args.file}")
        sys.exit(1)

    with open(path) as f:
        report_data = json.load(f)

    print_summary(report_data)


def cmd_analyze(args):
    """Analyze results from a JSON file."""
    import json
    from text_to_sql_benchmark.evaluation.result import (
        EvaluationResult,
    )
    from text_to_sql_benchmark.reporting import (
        print_analysis,
    )

    path = Path(args.file)
    if not path.exists():
        print(f"File not found: {args.file}")
        sys.exit(1)

    with open(path) as f:
        data = json.load(f)

    raw = data.get("detailed_results", [])
    results = [
        EvaluationResult(
            test_id=r["test_id"],
            model=r["model"],
            agent=r["agent"],
            params_label=r["params_label"],
            level=r["level"],
            question=r["question"],
            generated_sql=r.get("generated_sql"),
            expected_sql=r["expected_sql"],
            generated_result=r.get("generated_result"),
            expected_result=r.get("expected_result"),
            exact_match=r["exact_match"],
            execution_match=r["execution_match"],
            component_f1_overall=r.get(
                "component_f1_overall", 0.0
            ),
            component_f1_breakdown=r.get(
                "component_f1_breakdown", {}
            ),
            row_f1=r.get("row_f1", 0.0),
            test_suite_match=r.get("test_suite_match"),
            test_suite_per_fixture=r.get(
                "test_suite_per_fixture", []
            ),
            gold_execution_time_s=r.get(
                "gold_execution_time_s", 0.0
            ),
            generated_execution_time_s=r.get(
                "generated_execution_time_s", 0.0
            ),
            ves=r.get("ves", 0.0),
        )
        for r in raw
    ]

    output_dir = getattr(args, "output_dir", None) or "."
    print_analysis(
        results,
        plots=getattr(args, "plots", False),
        output_dir=output_dir,
    )


def cmd_merge(args):
    """Merge multiple result JSON files into one."""
    import json
    from text_to_sql_benchmark.tools.merge import (
        merge_files,
    )

    try:
        report = merge_files(
            args.files,
            allow_duplicates=args.allow_duplicates,
        )
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}")
        sys.exit(1)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(report, f, indent=2)

    total = report["overall_metrics"]["total_cases"]
    print(
        f"Merged {len(args.files)} file(s) "
        f"({total} results) -> {args.output}"
    )


def main():
    parser = argparse.ArgumentParser(
        prog="text-to-sql-bench",
        description=(
            "Text-to-SQL Benchmark Evaluation Tool"
        ),
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable debug logging",
    )

    subparsers = parser.add_subparsers(
        dest="command", required=True
    )

    # --- run ---
    run_parser = subparsers.add_parser(
        "run", help="Run the benchmark"
    )
    run_parser.add_argument(
        "--config", default="config.toml",
        help="Path to config.toml",
    )
    run_parser.add_argument(
        "--env", default=".env",
        help="Path to .env file",
    )
    run_parser.add_argument(
        "--models",
        help="Comma-separated model names "
             "(overrides config)",
    )
    run_parser.add_argument(
        "--agents",
        help="Comma-separated agent names "
             "(overrides config)",
    )
    run_parser.add_argument(
        "--max-cases", type=int, default=None,
        help="Max test cases per combination",
    )
    run_parser.add_argument(
        "--dataset",
        help="Path to dataset JSON "
             "(overrides config)",
    )
    run_parser.add_argument(
        "--log-file",
        help="Path to save execution log file "
             "(overrides default)",
    )
    run_parser.add_argument(
        "--analyze",
        action="store_true",
        help="Print analysis tables after the run",
    )
    run_parser.add_argument(
        "--plots",
        action="store_true",
        help="Generate plots (requires matplotlib)",
    )
    run_parser.set_defaults(func=cmd_run)

    # --- view ---
    view_parser = subparsers.add_parser(
        "view", help="View results from JSON file"
    )
    view_parser.add_argument(
        "file", help="Path to results JSON file",
    )
    view_parser.set_defaults(func=cmd_view)

    # --- analyze ---
    analyze_parser = subparsers.add_parser(
        "analyze",
        help="Analyze results from a saved JSON file",
    )
    analyze_parser.add_argument(
        "file", help="Path to results JSON file",
    )
    analyze_parser.add_argument(
        "--plots",
        action="store_true",
        help="Generate plots (requires matplotlib)",
    )
    analyze_parser.add_argument(
        "--output-dir",
        default=".",
        help="Directory for plot output files",
    )
    analyze_parser.set_defaults(func=cmd_analyze)

    # --- merge ---
    merge_parser = subparsers.add_parser(
        "merge",
        help="Merge multiple result JSON files into one",
    )
    merge_parser.add_argument(
        "files",
        nargs="+",
        help="Input benchmark result JSON files",
    )
    merge_parser.add_argument(
        "-o", "--output",
        required=True,
        help="Output JSON file path",
    )
    merge_parser.add_argument(
        "--allow-duplicates",
        action="store_true",
        help=(
            "Allow merging files that share "
            "(test_id, model, agent, params_label) "
            "combinations"
        ),
    )
    merge_parser.set_defaults(func=cmd_merge)

    args = parser.parse_args()

    logging.basicConfig(
        level=(
            logging.DEBUG
            if args.verbose
            else logging.INFO
        ),
        format=(
            "%(asctime)s %(levelname)s "
            "%(name)s: %(message)s"
        ),
    )

    args.func(args)


def setup_file_logging(
    log_path: str,
    verbose: bool = False,
) -> logging.FileHandler:
    """Add a FileHandler to the root logger."""
    Path(log_path).parent.mkdir(
        parents=True, exist_ok=True
    )
    handler = logging.FileHandler(
        log_path, encoding="utf-8"
    )
    handler.setLevel(
        logging.DEBUG if verbose else logging.INFO
    )
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s %(levelname)s "
            "%(name)s: %(message)s"
        )
    )
    logging.getLogger().addHandler(handler)
    return handler
