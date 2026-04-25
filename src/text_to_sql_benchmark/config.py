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


def load_config(
    config_path: str = "config.toml",
    env_path: str = ".env",
) -> BenchmarkConfig:
    """Load configuration from TOML file and environment."""
    load_dotenv(env_path)

    config_file = Path(config_path)
    if not config_file.exists():
        raise FileNotFoundError(
            f"Config file not found: {config_path}"
        )

    with open(config_file, "rb") as f:
        toml_data = tomllib.load(f)

    benchmark = toml_data.get("benchmark", {})
    models = toml_data.get("models", {})
    agents = toml_data.get("agents", {})
    reporting = toml_data.get("reporting", {})
    agent_params = toml_data.get(
        "agent_params", [{}]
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
        results_dir=benchmark.get(
            "results_dir", "results"
        ),
        max_cases=benchmark.get("max_cases", 0),
        models=models.get("list", []),
        agents=agents.get("list", []),
        save_json=reporting.get("save_json", True),
        print_summary=reporting.get(
            "print_summary", True
        ),
        save_log=reporting.get("save_log", False),
        db=db_config,
        agent_params=agent_params,
    )
