# Dataset Curation Guide — Transparencia Benchmark

A practical reference for contributors who add or review questions in
`data/benchmark_transparencia_v1.json`.

---

## 1. Overview

The `transparencia` benchmark is a curated set of natural-language questions paired with
gold SQL queries over a PostgreSQL database covering 27–28 municipalities in the Campos
das Vertentes / São João del-Rei region of Minas Gerais (single-year snapshot, 2025).

The goal is to measure how well a Text-to-SQL agent can translate fiscal-transparency
questions into correct SQL. Two metrics drive the evaluation:

- **EM (Exact Match):** the generated SQL is parsed and compared clause-by-clause to the
  gold SQL as sets/tuples. Order-insensitive for SELECT and WHERE; order-sensitive for
  ORDER BY. A query passes EM only when every clause matches exactly.
- **EX (Execution Match):** both queries are run against the live database and their result
  sets are compared as strings. Order-insensitive unless the gold SQL contains `ORDER BY`,
  in which case row order must also match.

A question with a wrong gold SQL poisons both metrics for every model that is evaluated on
it. Correctness of the gold SQL is the single most critical quality gate.

---

## 2. Field Reference

Every entry in `benchmark_questions` is validated by the `BenchmarkQuestion` Pydantic
model defined in `src/text_to_sql_benchmark/dataset/schema.py`.

| Field | Type | Required | Description | Example value |
|-------|------|----------|-------------|---------------|
| `id` | `str` | Yes | Unique identifier. Use prefix + number: `E` = easy, `M` = medium, `H` = hard. | `"M3"` |
| `difficulty` | `"easy"` \| `"medium"` \| `"hard"` | Yes | Routing level (see Section 3). Validated by regex. | `"medium"` |
| `input` | `str` | Yes | The natural-language question exactly as a user would ask it. No SQL jargon. | `"Quais municípios gastaram mais de 10 milhões em educação em 2025?"` |
| `gold_sql` | `str` | Yes | The canonical correct SQL. Must run without error and return ≥ 1 row on the live DB. | `"SELECT municipio, SUM(valor) AS total FROM fato_despesa WHERE ..."` |
| `sql_components` | `list[str]` | No (defaults `[]`) | Every major SQL clause or keyword present: `"SELECT"`, `"JOIN"`, `"GROUP BY"`, `"HAVING"`, `"ORDER BY"`, `"LIMIT"`, `"SUM"`, `"COUNT"`, `"CTE"`, etc. Used for per-feature reporting. | `["SELECT", "SUM", "GROUP BY", "HAVING", "ORDER BY"]` |
| `tables` | `list[str]` | No (defaults `[]`) | Only the real DB tables named in FROM / JOIN clauses. Do **not** include CTE aliases. | `["fato_despesa", "dim_unidade_gestora"]` |
| `answer_spec` | `AnswerSpec` object | No | Contract for EX matching (see Section 5). Omit only for legacy questions; fill it for all new entries. | See Section 5 |
| `answer_spec.required_columns` | `list[str]` | — | Column aliases that must appear in the result. | `["municipio", "total"]` |
| `answer_spec.optional_columns` | `list[str]` | — | Columns that may or may not be present without failing the test. | `[]` |
| `answer_spec.numeric_tolerance` | `float` | — | Absolute tolerance for numeric comparisons. | `0.01` |
| `answer_spec.row_order` | `"ordered"` \| `"irrelevant"` \| `null` | — | Whether row order must match. | `"ordered"` |
| `persona` | `"cidadao"` \| `"jornalista"` \| `"auditor"` \| `"gestor"` | No | The type of user who would plausibly ask this question. See Section 4. | `"jornalista"` |
| `tags` | `list[str]` | No | Free-form labels for grouping: `"ranking"`, `"agregacao"`, `"temporal"`, `"data_quality"`, `"join"`, `"filtro_municipio"`, `"filtro_funcao"`, `"window"`, `"cte"`, `"estornos"`. | `["ranking", "agregacao"]` |
| `phrasing_style` | `"imperativo"` \| `"interrogativo"` \| `"indireto"` | No | Grammatical form of the question. | `"interrogativo"` |
| `sql_features` | `list[str]` | No | Low-level SQL features used: `"sum"`, `"count"`, `"avg"`, `"group_by"`, `"order_by"`, `"limit"`, `"having"`, `"inner_join"`, `"left_join"`, `"cte"`, `"row_number"`, `"rank"`, `"lag"`, `"ilike"`, `"split_part"`, `"substring"`, `"extract"`, `"except"`, `"distinct"`. | `["sum", "group_by", "having", "ilike"]` |
| `notes` | `str` \| `null` | No | Anything a reviewer needs to understand an unusual design choice — especially data-quality workarounds. | `"data_quality: usa ILIKE para capturar EDUCAÇÃO e EDUCACAO"` |

---

## 3. Difficulty Levels

### easy

**Allowed:** single-table queries; simple aggregates (`COUNT`, `SUM`, `AVG`); `WHERE` with
equality or range filters; `GROUP BY`; `ORDER BY`; `LIMIT`; no joins; no subqueries;
no window functions; no CTEs.

**Not allowed:** multi-table joins; `HAVING`; subqueries; string-manipulation functions.

**Real example (E2):**

```
input:    "Liste os 10 municípios com maior total de despesas em 2025."
gold_sql: SELECT municipio, SUM(valor) AS total
          FROM fato_despesa
          WHERE exercicio = 2025
          GROUP BY municipio
          ORDER BY total DESC, municipio ASC
          LIMIT 10
```

**Common pitfalls:**
- Writing `WHERE funcao = '10 - SAÚDE'` without `ILIKE` — misses the unaccented variant
  and produces a silently wrong total. At easy level, avoid filtering on `funcao` unless
  the exact single value is a non-health, non-education function that has no accent variant
  (e.g., `'04 - ADMINISTRAÇÃO'` has no duplicate — but verify first).
- Adding `ORDER BY` without a tiebreaker column. If two municipalities have identical
  totals, row order is non-deterministic and EX will fail intermittently. Always add a
  stable secondary sort (e.g., `municipio ASC`).

---

### medium

**Allowed:** everything in easy, plus: multi-table `INNER JOIN` / `LEFT JOIN`; `HAVING`;
date functions (`EXTRACT`, `DATE_TRUNC`); string functions (`ILIKE`, `SUBSTRING`,
`SPLIT_PART`, `TRIM`); simple subqueries; cross-table aggregates.

**Not allowed:** window functions (`ROW_NUMBER`, `RANK`, `LAG`, etc.); CTEs; `EXCEPT`/
`INTERSECT` set operations; multi-level subqueries (subquery inside subquery).

**Real example (M3):**

```
input:    "Quais municípios gastaram mais de 10 milhões em educação (função 12) em 2025?"
gold_sql: SELECT municipio, SUM(valor) AS total
          FROM fato_despesa
          WHERE funcao ILIKE '12 - EDUCA%'
            AND exercicio = 2025
          GROUP BY municipio
          HAVING SUM(valor) > 10000000
          ORDER BY total DESC, municipio ASC
```

**Common pitfalls:**
- Forgetting the composite join key when joining to `dim_unidade_gestora`. The correct
  join requires three columns: `municipio`, `exercicio`, and `unidade_gestora_id = id`.
  Missing any one of them causes a Cartesian product.
- Using `WHERE` instead of `HAVING` to filter on an aggregated value. The query will fail
  or return wrong results.
- Filtering `funcao = '10 - SAÚDE'` (equality) in a medium question: at this level use
  `ILIKE '10 - SAUDE%'` or `SUBSTRING(funcao, 1, 2) = '10'` to handle accent variants.

---

### hard

**Allowed:** everything in medium, plus: CTEs (`WITH`); window functions (`ROW_NUMBER`,
`RANK`, `DENSE_RANK`, `LAG`, `LEAD`, `SUM OVER`); set operations (`EXCEPT`, `INTERSECT`,
`UNION`); multi-CTE queries; cross-fact-table comparisons; JSONB operators; complex string
extraction.

**Real example (H1):**

```
input:    "Para cada município, liste o maior empenho de 2025 usando ROW_NUMBER."
gold_sql: WITH ranked AS (
            SELECT municipio, id, valor,
                   ROW_NUMBER() OVER (
                     PARTITION BY municipio
                     ORDER BY valor DESC, id ASC
                   ) AS rn
            FROM fato_despesa
            WHERE exercicio = 2025
          )
          SELECT municipio, id, valor
          FROM ranked
          WHERE rn = 1
          ORDER BY valor DESC, municipio ASC
```

**Common pitfalls:**
- Window function `PARTITION BY` without a deterministic `ORDER BY` inside the window.
  Two rows with the same value will get non-deterministic row numbers. Add a stable
  secondary sort (`id ASC`) inside the window's `ORDER BY`.
- CTEs that reference real table names as aliases. The `tables` field must list only real
  tables, not CTE alias names (e.g., list `fato_despesa`, not `ranked`).
- Multi-CTE queries where the final `ORDER BY` lacks a tiebreaker — same EX failure mode
  as at easy level.

---

## 4. Personas

### cidadao

**Vocabulary style:** Informal, civic language. Uses "município", "dinheiro",
"gastos", "quanto foi gasto". Avoids technical fiscal terminology. Phrases questions as
a taxpayer curious about public spending in their town. Does not know SQL table names.

**Representative example (E1):**
```
"Qual o valor total empenhado em despesas no exercício de 2025 em São João del Rei?"
```

**Typical difficulty range:** easy to medium. Questions are usually single-municipality
lookups, totals, or simple rankings. Rarely need joins beyond `dim_unidade_gestora`.

---

### jornalista

**Vocabulary style:** Fact-seeking, comparative, ranked. Uses phrases like "quais
municípios", "os 10 maiores", "quem mais gastou". Comfortable with fiscal vocabulary
("licitação", "modalidade", "receita") but does not use SQL jargon. Often interested in
outliers and rankings that make a news story.

**Representative example (M3):**
```
"Quais municípios gastaram mais de 10 milhões em educação (função 12) em 2025?"
```

**Typical difficulty range:** easy to hard. Frequently involves rankings, cross-table
comparisons, or extracting embedded identifiers (CPF/CNPJ) to trace creditors.

---

### auditor

**Vocabulary style:** Precise and procedural. Uses formal terms: "unidade gestora",
"dotação orçamentária", "modalidade de licitação", "valor liquidado". Questions are
designed to detect anomalies, verify compliance, and cross-reference tables. Expects
multi-table joins.

**Representative example (M1):**
```
"Qual o total empenhado por unidade gestora em São João del Rei em 2025?"
```

**Typical difficulty range:** medium to hard. Often involves joins, string extraction
(normalizing `funcao` codes, extracting CNPJ from `credor`), and multi-source
comparisons.

---

### gestor

**Vocabulary style:** Operational and management-oriented. Uses terms like "execução
orçamentária", "saldo", "função", "subfunção". Interested in budget execution status,
monthly trends, and intra-municipality comparisons. Tolerates SQL-adjacent phrasing.

**Representative example (H3):**
```
"Compare o total de despesas de cada mês de 2025 em São João del Rei com o mês
anterior (variação absoluta) usando LAG."
```

**Typical difficulty range:** medium to hard. Frequently involves `EXTRACT`, `GROUP BY`
on date parts, window functions for time-series analysis, and budget vs. execution
comparisons across `fato_orcamento_despesa` and `fato_despesa`.

---

## 5. answer_spec Rules

`answer_spec` is the machine-readable contract that tells the EX comparator how to
validate the result. Always fill it for new questions.

### required_columns

List every column alias that the user would expect to see in the output. These are the
aliases from the `SELECT` clause (e.g., `total`, `municipio`, `nome`). If the agent
returns a result that is missing any of these columns, it fails EX regardless of values.

Rule: include every column that a reasonable user would need to interpret the answer. Do
not include intermediate columns used only inside CTEs.

### numeric_tolerance

| Case | Value | Reason |
|------|-------|--------|
| Monetary amounts (`valor`, `total`, sums of `valor`) | `0.01` | Two decimal places for BRL centavos; floating-point rounding across aggregations. |
| Ratios, percentages, averages that can be small | `0.0001` | Ratios like 0.1234 need finer tolerance than centavos. |
| Pure counts (`COUNT(*)`) | `0.0` | Integer results must be exact. |

### row_order

| Case | Value |
|------|-------|
| `gold_sql` has `ORDER BY` | `"ordered"` |
| `gold_sql` has no `ORDER BY` | `"irrelevant"` |
| Not specified | `null` (falls back to legacy behavior — avoid for new questions) |

**Why tiebreakers matter for determinism:** when the query has `ORDER BY total DESC` but
two rows share the same `total`, the database may return them in any order across
different runs. A test that expects `row_order: "ordered"` will fail intermittently. The
gold SQL must always include a stable secondary sort (e.g., `municipio ASC`, `id ASC`)
whenever the primary sort column is not guaranteed unique.

### Correct vs. incorrect answer_spec side by side

**Incorrect** (for a ranked query with ORDER BY):

```json
{
  "required_columns": ["total"],
  "optional_columns": [],
  "numeric_tolerance": 0.0,
  "row_order": "irrelevant"
}
```

Problems: `municipio` is missing from `required_columns`; `numeric_tolerance` is 0 for a
monetary sum; `row_order` is `"irrelevant"` but the query has `ORDER BY`.

**Correct:**

```json
{
  "required_columns": ["municipio", "total"],
  "optional_columns": [],
  "numeric_tolerance": 0.01,
  "row_order": "ordered"
}
```

---

## 6. Known Data Quality Traps

These are recurring issues in the `transparencia` database that require specific SQL
patterns. Getting them wrong produces silently incorrect gold SQL.

### Trap 1 — SAUDE/SAÚDE duplication in `funcao`

The `funcao` column in `fato_despesa` and `fato_orcamento_despesa` contains both
accented and unaccented variants of the same function code:

```
'10 - SAÚDE'   →  26,820 rows
'10 - SAUDE'   →  25,351 rows
```

A query with `WHERE funcao = '10 - SAÚDE'` misses ~49% of health expenditures. The same
duplication exists for `'12 - EDUCAÇÃO'` / `'12 - EDUCACAO'` and likely others.

**Correct pattern for filtering by function:** use `ILIKE` with a wildcard, or normalize
with `SUBSTRING` to extract only the numeric prefix:

```sql
-- Option A: ILIKE with prefix wildcard
WHERE funcao ILIKE '10 - SAUDE%'

-- Option B: extract the 2-digit code (most robust)
WHERE SUBSTRING(funcao FROM 1 FOR 2) = '10'

-- Option C: for grouping/aggregation, normalize to 4-char code to merge variants
SELECT SUBSTRING(funcao FROM 1 FOR 4) AS codigo_funcao, SUM(valor_orcado) AS total
FROM fato_orcamento_despesa
WHERE exercicio = 2025
GROUP BY codigo_funcao
ORDER BY total DESC, codigo_funcao ASC
LIMIT 5;
```

Option B / C is preferred for aggregation queries because it groups both variants under
the same code. Option A is acceptable for filtering when the wildcard captures both.
**Never use exact equality on `funcao` for education or health functions.**

---

### Trap 2 — CPF/CNPJ embedded in `credor`

The `credor` column in `fato_despesa` (and `dim_empenho_subempenho`) stores the
taxpayer identifier inline:

```
'I.N.S.S. - CPF/CNPJ: 29.979.036/0001-40'
'FOLHA DE PAGAMENTO - CPF/CNPJ: 17.749.896/0001-09'
```

Grouping by `credor` directly can split the same entity across multiple name variants.
To extract or filter by CNPJ, use `SPLIT_PART`:

```sql
-- Extract the CNPJ portion and count appearances
SELECT TRIM(SPLIT_PART(credor, 'CPF/CNPJ:', 2)) AS cnpj,
       COUNT(*) AS qtd
FROM fato_despesa
WHERE credor LIKE '%CPF/CNPJ:%'
GROUP BY cnpj
ORDER BY qtd DESC, cnpj ASC
LIMIT 10;
```

Note: `dim_contrato` stores CPF/CNPJ separately in `cpf_ou_cnpj` — use that column
directly when querying contracts.

---

### Trap 3 — valor_empenhado vs. valor_liquidado vs. valor_pago

`dim_empenho_subempenho` tracks three distinct legal/accounting stages. They are **not**
the same amount at different points in time, and must never be summed together:

| Column | Stage | What it means |
|--------|-------|---------------|
| `valor_empenhado` | Empenho | Budget reserved. The legal commitment exists but goods/services may not yet be delivered. 34.7% NULL. |
| `valor_liquidado` | Liquidação | Delivery confirmed by the government unit. The obligation to pay is recognised. 17.6% NULL. |
| `valor_pago` | Pagamento | Cash transferred to the creditor. 20.6% NULL. |

**Always be explicit** about which stage a question asks for. "Quanto foi gasto" in
Portuguese fiscal context typically means "valor pago" (cash out), but verify with the
question context. A gold SQL that sums `valor_empenhado` when the question asks about
payments is wrong even if it runs successfully.

Example — correct SQL for "total paid to INSS":

```sql
SELECT SUM(s.valor_pago) AS total_pago
FROM dim_empenho_subempenho s
INNER JOIN fato_despesa d ON s.fato_despesa_id = d.id
WHERE d.credor LIKE '%CPF/CNPJ: 29.979.036%'
  AND d.exercicio = 2025;
```

---

## 7. Validation Checklist (before submitting a question)

Go through this list in order before opening a PR.

1. **Run `gold_sql` on the live DB.** The query must execute without error and return at
   least one row. A gold SQL that returns zero rows makes the question untestable.

2. **If `ORDER BY` + `LIMIT` → verify tiebreaker.** Open the result set and check
   whether the last rows in the LIMIT window share the same value on the primary sort
   column. If they do, add a second sort column with a unique or near-unique value (e.g.,
   `id ASC`, `municipio ASC`) to make ordering deterministic.

3. **Fill `answer_spec` completely.** Every new question must have `required_columns`
   (all expected output columns), `numeric_tolerance` (0.01 for monetary, 0.0 for
   counts), and `row_order` (`"ordered"` if `ORDER BY` is present, `"irrelevant"`
   otherwise).

4. **`sql_components` lists every major SQL clause used.** Include `"JOIN"` when any
   join is present, `"HAVING"` when HAVING is used, `"CTE"` when `WITH` is used, and
   `"ORDER BY"` / `"LIMIT"` when present. Missing entries skew per-feature metrics.

5. **`tables` lists only real FROM/JOIN tables.** CTE alias names (e.g., `ranked`,
   `mensal`, `r`, `d`) must not appear in `tables`. List only table names that exist in
   the database schema.

6. **Run the dataset validator:**

   ```bash
   uv run python scripts/validate_dataset.py data/benchmark_transparencia_v1.json
   ```

   The script must report 0 errors. Fix any Pydantic validation errors or count
   mismatches before submitting.

---

## 8. Adding a New Question (step-by-step)

1. **Design intent.** Decide what SQL capability the question is testing and which persona
   would realistically ask it. Check that the capability is not already well-covered in
   the existing dataset (avoid duplicates with identical SQL structure).

2. **Write the gold SQL.** Write and iteratively refine the query in a SQL client against
   the live `transparencia` database. Apply the patterns from Section 6 for any
   `funcao` filters or `credor` extractions.

3. **Verify on the DB.** Run the final query. Confirm it returns ≥ 1 row. If it uses
   `ORDER BY`, scan the result for ties on the primary sort column and add a tiebreaker
   if needed.

4. **Assign an ID.** Use the next available sequential ID for the difficulty level
   (`E34`, `M35`, `H34`, etc.). Check the existing dataset to avoid collisions.

5. **Fill all JSON fields.** At minimum: `id`, `difficulty`, `input`, `gold_sql`,
   `sql_components`, `tables`, `answer_spec`, `persona`. Add `tags`, `phrasing_style`,
   `sql_features`, and `notes` where relevant.

6. **Update `benchmark_metadata.total_questions`** and `distribution` counts in the JSON
   header to reflect the new total. The Pydantic validator enforces that `total_questions`
   matches the actual count.

7. **Run the validator:**

   ```bash
   uv run python scripts/validate_dataset.py data/benchmark_transparencia_v1.json
   ```

   Fix any errors reported before proceeding.

8. **Open a PR.** Include in the PR description: the question text, the gold SQL, and
   the output of the validator showing 0 errors. For non-trivial SQL (any hard question,
   or any query using data-quality workarounds), paste the actual DB result in a comment
   to give reviewers a baseline to verify against.
