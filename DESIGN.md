# Design

## Goal
Answer plain-English questions about one month of NYC yellow taxi trips, with the SQL behind every answer, and prove it works with a graded evaluation, not a demo.

## Architecture
```
question
   │
   ▼
┌────────────── LangGraph ──────────────┐
│ call_model ──tool calls──▶ run_tools  │
│     ▲                        │        │
│     └────────tool results────┘        │
│ call_model ──submit_answer──▶ END     │
└───────────────────────────────────────┘
   │                       │
Claude (Messages API,      Warehouse: ClickHouse over HTTPS (8443),
 official anthropic SDK)   or chdb (embedded ClickHouse) for local runs
```

- **Model turn** (`call_model`): one Messages API call with four tools. Effort is set explicitly; server-side refusal fallbacks are on. Any stop other than `tool_use` ends the run with that reason recorded.
- **Tools** (`run_tools`): `list_tables`, `describe_table`, `run_readonly_sql`, and `submit_answer(answer, sql)`. All tool schemas are strict. Database errors and refusals go back to the model as `is_error` results so it can fix its query.
- **Stop**: `submit_answer`, a non-tool stop (refusal, max tokens), or a 12-turn cap.
- After the run, the submitted SQL is re-run so the graded rows are exactly what that SQL returns.

## Safety: three layers on every agent query
1. **Guard** (`guard.py`): one statement only, must start with SELECT or WITH, no write or admin keywords, no SETTINGS clause, no table functions that reach outside the database (url, s3, file, remote, ...). Comments and string literals are stripped before checking, so `'drop table'` inside a string is fine and `/* */ ALTER` is not.
2. **Wrapper**: `SELECT * FROM (<query>) LIMIT 201 SETTINGS max_execution_time=20, readonly=1`. The engine itself refuses writes and outside table functions even if the guard missed one.
3. **Database user**: `taxi_agent` with `readonly = 2` and SELECT grants only (`sql/03_readonly_user.sql`).

Query results are passed to the model as data, and the system prompt says text inside them is never an instruction.

## Evaluation
- `eval/questions.json`: 10 questions, each with a reference query. Expected answers are never typed in by hand; they come from running the reference SQL on the same database, so the eval works on ClickHouse Cloud, a local file or the test fixture.
- **Pass rule**, all three must hold:
  1. *SQL shown*: the agent submitted its SQL, and that exact SQL ran successfully during the session.
  2. *Exact match*: the rows that SQL returns equal the reference rows (numbers at 2 decimals; every reference column must appear in the agent's result; order checked only for ranking questions).
  3. *Answer states the result*: every value in the reference result appears in the written answer.
- **Grader self-tests**, so the grader itself is checked:
  - `--oracle` runs the reference SQL as the "agent". It must score 10/10.
  - `--mutant` swaps `total_amount` for `fare_amount`, a common, quiet bug (fare is only the base fare, before tips, tolls and surcharges). It must fail the two revenue questions and pass the rest.

## Data
- `trips`: NYC TLC yellow taxi trips, August 2024, schema as published by TLC.
- `zones`: TLC taxi zone lookup.
- `sql/02_load_from_tlc.sql` loads both into ClickHouse straight from TLC's public files with `url()`. `scripts/load_local.py` loads downloaded copies into chdb.
- `tests/fixture.py` builds a small seeded dataset with the same columns for tests and CI. It is synthetic and never used for reported results.

## Not in scope
- One month, two tables. No auth layer in front; it's a single-user tool.
- 10 questions is a smoke test, not a benchmark.
