# Text-to-SQL Benchmark

![Python](https://img.shields.io/badge/python-3.12.3-blue)

A standalone evaluation framework for benchmarking **Text-to-SQL agents**
against a curated dataset of natural-language questions over a Brazilian
municipal public-finance database. It measures agent quality with two standard
metrics — **Exact Match (EM)** and **Execution Accuracy (EX)** — and evaluates
any combination of models, agents, and agent parameter sets in a single run.

The agents themselves live in the
[`inconfidente_agent`](../inconfidente_agent) package, linked here as an
editable dependency.

## Features

- **Exact Match (EM):** Clause-level comparison of generated vs. gold SQL via
  `sqlglot` (SELECT / WHERE / GROUP BY as sets, ORDER BY as a tuple, FROM as a
  set of table names), so logically equivalent queries with reordered clauses
  are treated as equal.
- **Execution Accuracy (EX):** Executes both queries against the real database
  and compares result sets — order-insensitive unless the gold query has an
  `ORDER BY`.
- **Multi-model, multi-agent, multi-params:** Evaluate the full
  model × agent × parameter-set × question grid in one run.
- **Difficulty stratification:** Questions are Easy / Medium (Non-Nested) /
  Advanced (Nested), following the DIN-SQL routing scheme; metrics are reported
  per level.
- **LM Studio integration:** Optionally loads each model into LM Studio with a
  configured context length (via the `lms` CLI) before running its cases.
- **Pydantic-validated datasets** and **timestamped JSON result exports** for
  later analysis.
- **Rich CLI:** `run`, `view`, `analyze`, `errors`, and `merge` subcommands.

## Agents

Agent names in `config.toml` are resolved by `agents/registry.py` to classes in
the `inconfidente_agent` package:

| Name           | Description                                                        |
|----------------|-------------------------------------------------------------------|
| `Raw`          | Single-call baseline (question + schema → SQL, no pipeline).       |
| `Din`          | Full DIN-SQL pipeline (schema linking → routing → self-correction → error correction). |
| `DinAblation`  | `Din` with individual stages toggled off (stage-contribution study).|
| `DinFinetuned` | DIN pipeline tuned for a fine-tuned model's structured output.     |
| `ReactAgent`   | ReAct tool-calling loop.                                           |

## Project structure

```
.
├── config.toml                          # Runtime benchmark configuration
├── example.env                          # Template for database credentials
├── pyproject.toml                       # Manifest (deps, scripts, tooling)
├── data/
│   ├── benchmark_transparencia_v2.json  # Main dataset (240 questions) — default
│   ├── benchmark_transparencia_dev.json # Dev/selection split
│   ├── benchmark_transparencia_v1.json  # Previous dataset version
│   ├── candidates_v2_batch*.json        # Candidate pools used to build v2
│   └── legacy/                           # Older datasets (kept for reference)
├── results/                             # Benchmark output (git-ignored)
├── src/text_to_sql_benchmark/
│   ├── cli.py                           # CLI entry point (run/view/analyze/errors/merge)
│   ├── config.py                        # TOML + .env configuration loader
│   ├── agents/registry.py               # Agent name → class resolver
│   ├── dataset/                         # JSON loader + Pydantic schema
│   ├── db/connection.py                 # PostgreSQL connection wrapper
│   ├── evaluation/
│   │   ├── metrics.py                   # EM and EX implementations
│   │   ├── result.py                    # EvaluationResult dataclass
│   │   └── runner.py                    # Benchmark orchestrator
│   └── reporting/                       # Console tables + JSON export + analysis
└── tests/                               # pytest suite
```

## Prerequisites

- **Python 3.12.3** (exact version required)
- **uv** package manager ([install](https://docs.astral.sh/uv/getting-started/installation/))
- **PostgreSQL** with the `inconfidente_llm` schema loaded (see
  [`inconfidente-ingest-data`](../inconfidente-ingest-data))
- The **`inconfidente_agent`** package at `../inconfidente_agent` (linked
  automatically by `uv sync` as an editable dependency)
- *(optional)* **LM Studio** with the `lms` CLI, if `[lmstudio].enabled = true`

## Installation

```bash
uv sync                 # creates the venv, installs deps + editable inconfidente_agent
cp example.env .env     # then edit with your DB credentials
```

```dotenv
DB_USER="postgres"
DB_PASSWORD="postgres"
DB_HOST="localhost"
DB_PORT="5432"
DB_NAME="inconfidente_llm"
```

## Configuration

Runtime settings live in `config.toml`. CLI flags override it.

```toml
[benchmark]
dataset = "data/benchmark_transparencia_v2.json"
results_dir = "results"
max_cases = 0                 # 0 = run all questions

[lmstudio]
enabled = true
context_length = 16384        # n_ctx applied to every model at load time
unload_before_load = true     # free VRAM before loading the next model

[models]
list = ["qwen/qwen3-14b"]

[agents]
list = ["Din"]

[reporting]
save_json = true
print_summary = true

# Optional: parameter sets swept per agent (each entry needs a `label`)
[[agent_params]]
label = "full"
context_mode = "full"

# Optional: per-model overrides, matched to an agent_params entry by `label`
[[model_agent_params]]
```

| Section            | Key              | Description                                               |
|--------------------|------------------|-----------------------------------------------------------|
| `benchmark`        | `dataset`        | Path to the benchmark questions JSON                       |
| `benchmark`        | `results_dir`    | Output directory                                          |
| `benchmark`        | `max_cases`      | Limit questions per combo (0 = all)                       |
| `lmstudio`         | `enabled`        | Load models into LM Studio before running their cases     |
| `lmstudio`         | `context_length` | `n_ctx` applied at load time                              |
| `models`           | `list`           | Model identifiers to evaluate                             |
| `agents`           | `list`           | Agent names (see the table above)                         |
| `[[agent_params]]` | *(array)*        | Parameter sets swept per agent, each keyed by `label`     |
| `[[model_agent_params]]` | *(array)*  | Per-model overrides of a param set, matched by `label`    |
| `reporting`        | `save_json` / `print_summary` | Persist JSON / print the summary table       |

## Usage

### Run the benchmark

```bash
uv run text-to-sql-bench run
uv run text-to-sql-bench run --max-cases 10
uv run text-to-sql-bench run --models "qwen3:14b" --agents "Din,ReactAgent"
uv run text-to-sql-bench run --dataset data/benchmark_transparencia_dev.json
uv run text-to-sql-bench run --config config_ref_open.toml
uv run text-to-sql-bench -v run                 # debug logging
```

Each run writes a timestamped directory:

```
results/<YYYYMMDD_HHMMSS>/
├── results.json        # full per-question results + aggregated metrics
├── benchmark.log       # run log
└── analysis/           # plots/tables (when analysis is produced)
```

### Inspect and analyze results

```bash
uv run text-to-sql-bench view    results/<timestamp>/results.json   # summary tables
uv run text-to-sql-bench analyze results/<timestamp>/results.json   # analysis report + plots
uv run text-to-sql-bench errors  results/<timestamp>/results.json   # error breakdown
uv run text-to-sql-bench merge   ...                                # merge multiple run files
```

## Dataset format

Datasets are JSON validated by the Pydantic schemas in `dataset/schema.py`:

```json
{
  "benchmark_metadata": {
    "name": "...", "version": "2.0", "total_questions": 240,
    "database": "inconfidente",
    "tables": ["receita", "detalhes_despesa", "item_despesa", "fatura_despesa"]
  },
  "benchmark_questions": [
    {
      "id": "E1",
      "difficulty": "easy",
      "input": "Qual o valor total de receita arrecadada pelo municipio de Barroso?",
      "gold_sql": "SELECT SUM(valor) AS total_receita FROM receita WHERE municipio = 'Barroso'",
      "sql_components": ["SUM", "WHERE"],
      "tables": ["receita"]
    }
  ]
}
```

Difficulty maps to the DIN-SQL routing classification:

| Level    | DIN-SQL Route  | Characteristics                                            |
|----------|----------------|------------------------------------------------------------|
| Easy     | E              | Single table, no JOINs, no subqueries                      |
| Medium   | M (Non-Nested) | JOINs across 2+ tables, no subqueries / CTEs / windows     |
| Advanced | A (Nested)     | Subqueries, CTEs, window functions, or set operations      |

## Evaluation metrics

### Exact Match (EM)

Parses both queries with `sqlglot` and compares clauses:

- **SELECT** and **GROUP BY** → unordered sets
- **WHERE** conditions (split on `AND`) → unordered set
- **FROM** tables (including JOINs) → set of table names
- **ORDER BY** → ordered tuple
- **HAVING** / **LIMIT** → string comparison

Two queries differing only in clause/column ordering are equal. If parsing
fails, a normalized string comparison is used as a fallback.

### Execution Accuracy (EX)

Executes both queries against PostgreSQL and compares the result sets:

- **Without `ORDER BY`:** sorted before comparison (order-insensitive).
- **With `ORDER BY`:** compared in returned order (order-sensitive).

Tolerant to projection artifacts and column aliasing; `Decimal` values are
compared as floats.

## Testing

```bash
uv run pytest
uv run pytest tests/test_metrics.py     # single file
```

## Development

```bash
uv run ruff check src/ tests/           # line length: 79
uv run ruff format src/ tests/
```
