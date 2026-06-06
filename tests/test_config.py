"""Tests for configuration loading."""

import tempfile
from pathlib import Path

import pytest
from text_to_sql_benchmark.config import load_config, resolve_agent_params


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
        with tempfile.NamedTemporaryFile(suffix=".toml", delete=False) as f:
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

    def test_load_model_agent_params(self):
        toml_content = b"""
[benchmark]
dataset = "data/test.json"
results_dir = "out"
max_cases = 0

[models]
list = ["model-a"]

[agents]
list = ["Din"]

[reporting]
save_json = false
print_summary = true

[[agent_params]]
label = "temp0.0"
temperature = 0.0

[[model_agent_params]]
model = "model-a"
label = "temp0.0"
think_budget = 512
"""
        with tempfile.NamedTemporaryFile(suffix=".toml", delete=False) as f:
            f.write(toml_content)
            tmp_path = f.name

        config = load_config(
            config_path=tmp_path,
            env_path="nonexistent.env",
        )

        assert config.model_agent_params == [
            {"model": "model-a", "label": "temp0.0", "think_budget": 512}
        ]

        Path(tmp_path).unlink()

    def test_load_config_without_model_agent_params_defaults_empty(self):
        toml_content = b"""
[benchmark]
dataset = "data/test.json"
results_dir = "out"
max_cases = 0

[models]
list = ["model-a"]

[agents]
list = ["Din"]

[reporting]
save_json = false
print_summary = true
"""
        with tempfile.NamedTemporaryFile(suffix=".toml", delete=False) as f:
            f.write(toml_content)
            tmp_path = f.name

        config = load_config(
            config_path=tmp_path,
            env_path="nonexistent.env",
        )

        assert config.model_agent_params == []

        Path(tmp_path).unlink()


class TestLMStudioConfig:
    _BASE = b"""
[benchmark]
dataset = "data/test.json"
results_dir = "out"
max_cases = 0

[models]
list = ["model-a"]

[agents]
list = ["Din"]

[reporting]
save_json = false
print_summary = true
"""

    def _load(self, extra: bytes = b""):
        with tempfile.NamedTemporaryFile(suffix=".toml", delete=False) as f:
            f.write(self._BASE + extra)
            tmp_path = f.name
        try:
            return load_config(
                config_path=tmp_path, env_path="nonexistent.env"
            )
        finally:
            Path(tmp_path).unlink()

    def test_defaults_when_section_absent(self):
        cfg = self._load().lmstudio
        assert cfg.enabled is False
        assert cfg.unload_before_load is True
        assert cfg.gpu is None
        assert cfg.lms_path is None
        assert cfg.context_overrides == {}

    def test_parses_section(self):
        cfg = self._load(
            b"""
[lmstudio]
enabled = true
context_length = 16384
unload_before_load = false
gpu = "max"

[lmstudio.context_overrides]
"google/gemma-4-e2b" = 8192
"""
        ).lmstudio
        assert cfg.enabled is True
        assert cfg.context_length == 16384
        assert cfg.unload_before_load is False
        assert cfg.gpu == "max"
        assert cfg.context_overrides == {"google/gemma-4-e2b": 8192}

    def test_ctx_for_default_vs_override(self):
        cfg = self._load(
            b"""
[lmstudio]
enabled = true
context_length = 16384

[lmstudio.context_overrides]
"google/gemma-4-e2b" = 8192
"""
        ).lmstudio
        assert cfg.ctx_for("qwen/qwen3-14b") == 16384
        assert cfg.ctx_for("google/gemma-4-e2b") == 8192

    def test_empty_gpu_string_becomes_none(self):
        cfg = self._load(
            b"""
[lmstudio]
enabled = true
gpu = ""
"""
        ).lmstudio
        assert cfg.gpu is None


class TestResolveAgentParams:
    def test_no_overrides_returns_global_unchanged(self):
        global_params = [
            {"label": "temp0.0", "temperature": 0.0, "num_predict": 10_000}
        ]
        result = resolve_agent_params("any-model", global_params, [])
        assert result == global_params

    def test_override_merges_into_matching_label(self):
        global_params = [
            {"label": "temp0.0", "temperature": 0.0, "num_predict": 10_000}
        ]
        overrides = [
            {
                "model": "qwen/qwen3-14b",
                "label": "temp0.0",
                "think_budget": 1024,
            }
        ]
        result = resolve_agent_params(
            "qwen/qwen3-14b", global_params, overrides
        )
        assert result == [
            {
                "label": "temp0.0",
                "temperature": 0.0,
                "num_predict": 10_000,
                "think_budget": 1024,
            }
        ]

    def test_override_wins_on_conflicting_key(self):
        global_params = [{"label": "temp0.0", "temperature": 0.0}]
        overrides = [
            {"model": "gemma", "label": "temp0.0", "temperature": 0.6}
        ]
        result = resolve_agent_params("gemma", global_params, overrides)
        assert result[0]["temperature"] == 0.6

    def test_override_for_other_model_ignored(self):
        global_params = [{"label": "temp0.0", "temperature": 0.0}]
        overrides = [
            {"model": "other-model", "label": "temp0.0", "think_budget": 999}
        ]
        result = resolve_agent_params(
            "qwen/qwen3-14b", global_params, overrides
        )
        assert "think_budget" not in result[0]

    def test_unknown_label_creates_new_param_set(self):
        global_params = [{"label": "temp0.0", "temperature": 0.0}]
        overrides = [
            {
                "model": "gemma",
                "label": "think_on",
                "think_budget": 4096,
                "temperature": 0.6,
            }
        ]
        result = resolve_agent_params("gemma", global_params, overrides)
        assert len(result) == 2
        new_set = next(r for r in result if r["label"] == "think_on")
        assert new_set == {
            "label": "think_on",
            "think_budget": 4096,
            "temperature": 0.6,
        }

    def test_empty_model_agent_params_leaves_all_models_equal(self):
        global_params = [{"label": "temp0.0", "temperature": 0.0}]
        for model in ["modelA", "modelB", "modelC"]:
            result = resolve_agent_params(model, global_params, [])
            assert result == global_params

    def test_multiple_global_sets_all_merged_independently(self):
        global_params = [
            {"label": "temp0.0", "temperature": 0.0},
            {"label": "temp0.3", "temperature": 0.3},
        ]
        overrides = [{"model": "qwen", "label": "temp0.0", "num_ctx": 8192}]
        result = resolve_agent_params("qwen", global_params, overrides)
        assert len(result) == 2
        t0 = next(r for r in result if r["label"] == "temp0.0")
        t3 = next(r for r in result if r["label"] == "temp0.3")
        assert t0["num_ctx"] == 8192
        assert "num_ctx" not in t3

    def test_override_missing_label_raises_value_error(self):
        global_params = [{"label": "temp0.0", "temperature": 0.0}]
        overrides = [{"model": "gemma", "temperature": 0.6}]  # no label
        with pytest.raises(ValueError, match="missing the required 'label'"):
            resolve_agent_params("gemma", global_params, overrides)
