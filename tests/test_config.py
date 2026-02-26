"""Tests for configuration loading."""

import tempfile
from pathlib import Path

import pytest
from text_to_sql_benchmark.config import load_config


class TestConfig:

    def test_missing_config_file(self):
        with pytest.raises(FileNotFoundError):
            load_config("nonexistent.toml")

    def test_load_valid_config(self):
        toml_content = b"""
[benchmark]
dataset = "data/test.json"
results_dir = "out"
max_cases = 5

[models]
list = ["model-a"]

[agents]
list = ["Din"]

[reporting]
save_json = false
print_summary = true
"""
        with tempfile.NamedTemporaryFile(
            suffix=".toml", delete=False
        ) as f:
            f.write(toml_content)
            tmp_path = f.name

        config = load_config(
            config_path=tmp_path,
            env_path="nonexistent.env",
        )

        assert config.dataset_path == "data/test.json"
        assert config.results_dir == "out"
        assert config.max_cases == 5
        assert config.models == ["model-a"]
        assert config.agents == ["Din"]
        assert config.save_json is False
        assert config.print_summary is True

        Path(tmp_path).unlink()
