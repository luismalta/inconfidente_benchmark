"""Tests for CLI output path behaviour."""

import json
import logging
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from text_to_sql_benchmark.cli import cmd_run


def _make_args(**kwargs):
    """Build a minimal argparse-like namespace for cmd_run."""
    defaults = dict(
        config="config.toml",
        env=".env",
        models=None,
        agents=None,
        max_cases=2,
        dataset=None,
        log_file=None,
        analyze=False,
        plots=False,
        output_dir=None,
        verbose=False,
    )
    defaults.update(kwargs)
    return type("Args", (), defaults)()


def _stub_config(tmp_path):
    cfg = MagicMock()
    cfg.results_dir = str(tmp_path / "results")
    cfg.save_json = True
    cfg.save_log = True
    cfg.print_summary = False
    cfg.models = ["stub-model"]
    cfg.agents = ["StubAgent"]
    cfg.agent_params = [{}]
    cfg.dataset_path = "data/benchmark_questions.json"
    cfg.db.user = "u"
    cfg.db.password = "p"
    cfg.db.host = "localhost"
    cfg.db.port = 5432
    cfg.db.database = "db"
    return cfg


def _stub_benchmark(results_dir):
    """Patch everything cmd_run touches except CLI path logic."""
    report = {
        "overall_metrics": {"total_cases": 1},
        "detailed_results": [],
    }

    patches = [
        patch(
            "text_to_sql_benchmark.cli.load_config",
            return_value=_stub_config(results_dir),
        ),
        patch(
            "text_to_sql_benchmark.cli.load_dataset",
            return_value=[],
        ),
        patch(
            "text_to_sql_benchmark.cli.resolve_agents",
            return_value=[MagicMock()],
        ),
        patch(
            "text_to_sql_benchmark.cli.BenchmarkDBConnection",
        ),
        patch(
            "text_to_sql_benchmark.cli.TextToSQLBenchmark",
        ),
        patch(
            "text_to_sql_benchmark.cli.print_summary",
        ),
        patch(
            "text_to_sql_benchmark.cli.save_results",
        ),
    ]
    return patches, report


def test_cmd_run_creates_run_dir_with_fixed_filenames(
    tmp_path,
):
    patches, report = _stub_benchmark(tmp_path)

    with (
        patches[0] as mock_load_config,
        patches[1],
        patches[2],
        patches[3],
        patches[4] as mock_benchmark_cls,
        patches[5],
        patches[6] as mock_save_results,
    ):
        cfg = mock_load_config.return_value
        mock_benchmark_cls.return_value.get_report_data.return_value = (
            report
        )

        with patch(
            "text_to_sql_benchmark.cli.setup_file_logging"
        ) as mock_log:
            cmd_run(_make_args())

        # save_results called with path ending in results.json
        call_path = mock_save_results.call_args[0][1]
        p = Path(call_path)
        assert p.name == "results.json"
        # parent is a timestamped folder inside results_dir
        run_dir = p.parent
        assert run_dir.parent == Path(cfg.results_dir)
        # timestamp folder name has 15 chars: YYYYMMDD_HHMMSS
        assert len(run_dir.name) == 15
        assert run_dir.is_dir()

        # log called with path ending in benchmark.log
        log_call_path = mock_log.call_args[0][0]
        lp = Path(log_call_path)
        assert lp.name == "benchmark.log"
        # same run_dir
        assert lp.parent == run_dir


def test_cmd_run_json_and_log_share_same_run_dir(tmp_path):
    patches, report = _stub_benchmark(tmp_path)

    with (
        patches[0],
        patches[1],
        patches[2],
        patches[3],
        patches[4] as mock_benchmark_cls,
        patches[5],
        patches[6] as mock_save_results,
    ):
        mock_benchmark_cls.return_value.get_report_data.return_value = (
            report
        )

        with patch(
            "text_to_sql_benchmark.cli.setup_file_logging"
        ) as mock_log:
            cmd_run(_make_args())

        json_dir = Path(
            mock_save_results.call_args[0][1]
        ).parent
        log_dir = Path(mock_log.call_args[0][0]).parent
        assert json_dir == log_dir


def test_cmd_run_log_file_override_skips_run_dir_log(
    tmp_path,
):
    """When --log-file is given, that path is used as-is."""
    custom_log = str(tmp_path / "custom.log")
    patches, report = _stub_benchmark(tmp_path)

    with (
        patches[0],
        patches[1],
        patches[2],
        patches[3],
        patches[4] as mock_benchmark_cls,
        patches[5],
        patches[6] as mock_save_results,
    ):
        mock_benchmark_cls.return_value.get_report_data.return_value = (
            report
        )

        with patch(
            "text_to_sql_benchmark.cli.setup_file_logging"
        ) as mock_log:
            cmd_run(_make_args(log_file=custom_log))

        assert mock_log.call_args[0][0] == custom_log


from text_to_sql_benchmark.cli import cmd_analyze


def _make_analyze_args(file, output_dir=None, plots=False):
    return type("Args", (), dict(
        file=file,
        output_dir=output_dir,
        plots=plots,
    ))()


def test_cmd_analyze_defaults_to_analysis_sibling(tmp_path):
    """When --output-dir is not given, analysis/ goes next to the JSON."""
    results_file = tmp_path / "20260509_143022" / "results.json"
    results_file.parent.mkdir(parents=True)
    results_file.write_text(
        '{"detailed_results": [], "overall_metrics": {}}'
    )

    with patch(
        "text_to_sql_benchmark.cli.print_analysis"
    ) as mock_analysis:
        cmd_analyze(_make_analyze_args(str(results_file)))

    called_output_dir = mock_analysis.call_args[1]["output_dir"]
    expected = str(tmp_path / "20260509_143022" / "analysis")
    assert called_output_dir == expected


def test_cmd_analyze_respects_explicit_output_dir(tmp_path):
    """When --output-dir is given, it takes precedence."""
    results_file = tmp_path / "20260509_143022" / "results.json"
    results_file.parent.mkdir(parents=True)
    results_file.write_text(
        '{"detailed_results": [], "overall_metrics": {}}'
    )
    custom_dir = str(tmp_path / "custom_output")

    with patch(
        "text_to_sql_benchmark.cli.print_analysis"
    ) as mock_analysis:
        cmd_analyze(
            _make_analyze_args(
                str(results_file), output_dir=custom_dir
            )
        )

    called_output_dir = mock_analysis.call_args[1]["output_dir"]
    assert called_output_dir == custom_dir
