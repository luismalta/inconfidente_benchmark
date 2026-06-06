"""Configuration management for the benchmark."""

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass
class DBConfig:
    user: str
    password: str
    host: str
    port: str
    database: str


@dataclass
class LMStudioConfig:
    """Settings for programmatic LM Studio model (un)loading.

    ``context_length`` (n_ctx) is a *load-time* parameter — it cannot be
    passed per request through the OpenAI/Anthropic-compatible endpoint the
    agents use. The benchmark therefore (re)loads each model with the right
    n_ctx via the ``lms`` CLI before running its cases.
    """

    enabled: bool
    context_length: int
    unload_before_load: bool
    gpu: str | None
    lms_path: str | None
    context_overrides: dict[str, int]

    def ctx_for(self, model: str) -> int:
        """n_ctx for *model* (per-model override or the global default)."""
        return self.context_overrides.get(model, self.context_length)


@dataclass
class BenchmarkConfig:
    dataset_path: str
    results_dir: str
    max_cases: int
    models: list[str]
    agents: list[str]
    save_json: bool
    print_summary: bool
    save_log: bool
    db: DBConfig
    agent_params: list[dict]
    model_agent_params: list[dict]
    lmstudio: LMStudioConfig


def load_config(
    config_path: str = "config.toml",
    env_path: str = ".env",
) -> BenchmarkConfig:
    """Load configuration from TOML file and environment."""
    load_dotenv(env_path)

    config_file = Path(config_path)
    if not config_file.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    with open(config_file, "rb") as f:
        toml_data = tomllib.load(f)

    benchmark = toml_data.get("benchmark", {})
    models = toml_data.get("models", {})
    agents = toml_data.get("agents", {})
    reporting = toml_data.get("reporting", {})
    agent_params = toml_data.get("agent_params", [{}])
    model_agent_params = toml_data.get("model_agent_params", [])
    lmstudio = toml_data.get("lmstudio", {})

    gpu = lmstudio.get("gpu") or None
    lms_path = lmstudio.get("lms_path") or None
    lmstudio_config = LMStudioConfig(
        enabled=lmstudio.get("enabled", False),
        context_length=lmstudio.get("context_length", 4096),
        unload_before_load=lmstudio.get("unload_before_load", True),
        gpu=gpu,
        lms_path=lms_path,
        context_overrides=lmstudio.get("context_overrides", {}),
    )

    db_config = DBConfig(
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", "postgres"),
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        database=os.getenv("DB_NAME", "inconfidente_llm"),
    )

    return BenchmarkConfig(
        dataset_path=benchmark.get(
            "dataset", "data/benchmark_50_questions.json"
        ),
        results_dir=benchmark.get("results_dir", "results"),
        max_cases=benchmark.get("max_cases", 0),
        models=models.get("list", []),
        agents=agents.get("list", []),
        save_json=reporting.get("save_json", True),
        print_summary=reporting.get("print_summary", True),
        save_log=reporting.get("save_log", False),
        db=db_config,
        agent_params=agent_params,
        model_agent_params=model_agent_params,
        lmstudio=lmstudio_config,
    )


def resolve_agent_params(
    model: str,
    global_params: list[dict],
    model_overrides: list[dict],
) -> list[dict]:
    """Return agent param sets for *model* with per-label overrides applied.

    For each global param set, look up a matching override by label for
    this model and merge it in (override wins on key conflicts).
    Override entries whose label is absent from the global list are
    appended as new param sets exclusive to this model.
    """
    overrides: dict[str, dict] = {}
    for i, o in enumerate(model_overrides):
        if o.get("model") != model:
            continue
        label = o.get("label")
        if label is None:
            raise ValueError(
                f"model_agent_params entry #{i} for model "
                f"'{model}' is missing the required 'label' field."
            )
        overrides[label] = {
            k: v for k, v in o.items() if k not in ("model", "label")
        }
    result = []
    global_labels: set[str] = set()
    for p in global_params:
        label = p.get("label", "default")
        global_labels.add(label)
        merged = {**p, **overrides.get(label, {})}
        result.append(merged)
    for label, extra in overrides.items():
        if label not in global_labels:
            result.append({"label": label, **extra})
    return result
