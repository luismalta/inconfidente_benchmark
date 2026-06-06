# Text-to-SQL Benchmark

![Python](https://img.shields.io/badge/python-3.12-blue)

A standalone evaluation framework for benchmarking Text-to-SQL agents against a curated dataset of natural-language questions over a municipal public-finance database. The benchmark measures agent quality using two standard metrics -- Exact Match (EM) and Execution Accuracy (EX) -- and supports evaluating multiple model/agent combinations in a single run.

## Features

- **SPIDER-aligned Exact Match (EM):** Compares generated and gold SQL at the clause level (SELECT, WHERE, GROUP BY as sets; ORDER BY as a tuple) so that logically equivalent queries with reordered clauses are treated as equal.
- **Execution Accuracy (EX):** Executes both generated and gold SQL against the real database and compares result sets. Order-sensitive when the gold query contains ORDER BY.
- **Multi-agent, multi-model:** Configure any combination of agent implementations and LLM models in a single benchmark run.
- **Difficulty stratification:** Questions are classified as Easy, Medium (Non-Nested), or Advanced (Nested), following the DIN-SQL routing scheme. Metrics are reported per difficulty level.
- **Pydantic-validated dataset:** The benchmark dataset is loaded and validated against a strict schema before execution.
- **JSON result export:** Full per-question results and aggregated metrics are persisted to timestamped JSON files for later analysis.
- **CLI interface:** A single `text-to-sql-bench` command with `run` and `view` subcommands.

## Project Structure

```
.
├── config.toml                          # Runtime benchmark configuration
├── example.env                          # Template for database credentials
├── pyproject.toml                       # Project manifest (dependencies, scripts, tooling)
├── data/
│   ├── benchmark_50_questions.json      # 50-question dataset
│   └── benchmark_questions.json         # Extended question set
├── results/                             # Benchmark output (git-ignored)
├── src/text_to_sql_benchmark/
│   ├── __init__.py
│   ├── cli.py                           # CLI entry point (run / view)
│   ├── config.py                        # TOML + .env configuration loader
│   ├── agents/
│   │   └── registry.py                  # Agent name -> class resolver
│   ├── dataset/
│   │   ├── loader.py                    # JSON dataset loader
│   │   └── schema.py                    # Pydantic validation models
│   ├── db/
│   │   └── connection.py                # PostgreSQL connection wrapper
│   ├── evaluation/
│   │   ├── metrics.py                   # EM and EX metric implementations
│   │   ├── result.py                    # EvaluationResult dataclass
│   │   └── runner.py                    # Benchmark orchestrator
│   └── reporting/
│       ├── console.py                   # Terminal summary printer
│       └── json_export.py              # JSON result serializer
└── tests/
    ├── conftest.py                      # Shared pytest fixtures
    ├── test_config.py
    ├── test_dataset.py
    ├── test_metrics.py
    └── test_runner.py
```

## Prerequisites

- **Python 3.12.3** (exact version required)
- **uv** package manager ([install instructions](https://docs.astral.sh/uv/getting-started/installation/))
- **PostgreSQL** database with the `inconfidente_llm` schema loaded
- **inconfidente_agent** package available locally at `../inconfidente_agent` (provides the agent implementations: `Din`, `DinKnowledge`, `ReactAgent`)

## Installation

1. Clone the repository:

```bash
git clone <repository-url>
cd inconfidente_benchmark
```

2. Install dependencies with uv:

```bash
uv sync
```

This will create a virtual environment, install all runtime and dev dependencies, and link the local `inconfidente_agent` package as an editable dependency.

3. Set up environment variables by copying the template and filling in your database credentials:

```bash
cp example.env .env
```

Edit `.env` with your PostgreSQL connection details:

```
DB_USER="postgres"
DB_PASSWORD="postgres"
DB_HOST="localhost"
DB_PORT="5432"
DB_NAME="inconfidente_llm"
```

## Configuration

Runtime settings are controlled via `config.toml`:

```toml
[benchmark]
dataset = "data/benchmark_questions.json"
results_dir = "results"
max_cases = 0   # 0 means run all questions

[models]
list = [
    "qwen3:14b",
]

[agents]
list = [
    "Din",
    "DinKnowledge",
    "ReactAgent",
]

[reporting]
save_json = true
print_summary = true
```

| Section       | Key            | Description                                         |
|---------------|----------------|-----------------------------------------------------|
| `benchmark`   | `dataset`      | Path to the benchmark questions JSON file           |
| `benchmark`   | `results_dir`  | Directory for output files                          |
| `benchmark`   | `max_cases`    | Limit questions per model/agent combo (0 = all)     |
| `models`      | `list`         | LLM model identifiers to evaluate                   |
| `agents`      | `list`         | Agent class names to evaluate                        |
| `reporting`   | `save_json`    | Whether to persist results to JSON                   |
| `reporting`   | `print_summary`| Whether to print a summary table to the terminal     |

## Usage

### Run the benchmark

```bash
uv run text-to-sql-bench run
```

With custom options:

```bash
# Use a specific config file and limit to 10 questions
uv run text-to-sql-bench run --config config.toml --max-cases 10

# Override models and agents from the command line
uv run text-to-sql-bench run --models "qwen3:14b,llama3:8b" --agents "Din,ReactAgent"

# Use a different dataset
uv run text-to-sql-bench run --dataset data/benchmark_50_questions.json

# Enable debug logging
uv run text-to-sql-bench -v run
```

Results are saved to the `results/` directory as timestamped JSON files (e.g., `benchmark_results_20260225_214434.json`).

### View previous results

```bash
uv run text-to-sql-bench view results/benchmark_results_20260225_214434.json
```

This prints a formatted summary including overall EM/EX scores, breakdowns by difficulty level, by model, by agent, and by model+agent combination.

## Dataset Format

Benchmark datasets are JSON files validated by Pydantic. The expected structure:

```json
{
  "benchmark_metadata": {
    "name": "Inconfidente DIN-SQL Aligned Benchmark",
    "version": "1.0",
    "total_questions": 50,
    "distribution": { "easy (E)": 17, "non_nested (M)": 17, "nested (A)": 16 },
    "database": "inconfidente",
    "tables": ["receita", "detalhes_despesa", "item_despesa", "fatura_despesa"],
    "description": "..."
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

Each question has a difficulty level that maps to the DIN-SQL routing classification:

| Level      | DIN-SQL Route | Characteristics                                          |
|------------|---------------|----------------------------------------------------------|
| Easy       | E             | Single table, no JOINs, no subqueries                    |
| Medium     | M (Non-Nested)| JOINs between 2+ tables, no subqueries/CTEs/window functions |
| Advanced   | A (Nested)    | Subqueries, CTEs, window functions, or set operations    |

## Evaluation Metrics

### Exact Match (EM)

Compares the SQL structure of the generated query against the gold query at the clause level using sqlglot parsing:

- **SELECT** and **GROUP BY** clauses are compared as unordered sets.
- **WHERE** conditions are split on AND and compared as an unordered set.
- **FROM** tables (including JOINs) are compared as an unordered set.
- **ORDER BY** is compared as an ordered tuple.
- **HAVING** and **LIMIT** are compared as strings.

This means two queries that differ only in column ordering or WHERE-condition ordering are considered equivalent. If parsing fails, a normalized string comparison is used as a fallback.

### Execution Accuracy (EX)

Both the generated and gold SQL are executed against the real PostgreSQL database. The resulting row sets are compared:

- **Without ORDER BY:** Results are sorted before comparison (order-insensitive).
- **With ORDER BY:** Results are compared in their returned order (order-sensitive).

Decimal values are converted to floats for consistent comparison.

## Testing

```bash
uv run pytest
```

To run with verbose output:

```bash
uv run pytest -v
```

The test suite covers SQL normalization, exact match logic, execution match logic, dataset loading, configuration parsing, and the benchmark runner.

## Development

### Linting and formatting

The project uses Ruff with a line length of 79 characters:

```bash
uv run ruff check src/ tests/
uv run ruff format src/ tests/
```

## License

No license file was found. Consider adding a `LICENSE` file to define how others may use this project.
