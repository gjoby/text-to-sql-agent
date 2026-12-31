# Text-to-SQL agent over a ClickHouse lakehouse

Ask a question in plain English about NYC taxi trips. The agent writes SQL, runs it read-only against ClickHouse, and returns the answer **with the SQL it ran**, so you can check the work.

Built with LangGraph and Claude (official `anthropic` SDK). Graded by a 10-question evaluation set: a question passes only if the SQL is shown, its rows exactly match a reference query, and the written answer states those values.

```
$ python -m taxi_sql_agent "Which pickup borough had the most trips?"
```

## Why it's built this way
- **Answers you can verify.** Every answer carries its SQL, and the grader re-runs that SQL. A right number from a wrong query still fails.
- **Read-only, three times over.** A SQL guard, a `readonly=1` wrapper on every query, and a read-only database user. See [DESIGN.md](DESIGN.md).
- **The grader is tested too.** Reference SQL must score 10/10, and a known bug (summing `fare_amount` instead of `total_amount` for revenue) must fail.

## Data
NYC TLC yellow taxi trips for August 2024 plus the taxi zone lookup, from [NYC TLC Trip Record Data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page).

## Set up

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # fill in your settings
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

**ClickHouse (server or ClickHouse Cloud):** run `sql/01_tables.sql`, `sql/02_load_from_tlc.sql` (loads straight from TLC's files) and `sql/03_readonly_user.sql` as an admin, then set `WAREHOUSE=clickhouse` and the `CLICKHOUSE_*` values in `.env`. ClickHouse Cloud's HTTPS port is 8443.

**Local, no server:** download the August 2024 yellow taxi Parquet file and the zone lookup CSV from TLC, then
```bash
WAREHOUSE=chdb python -m scripts.load_local yellow_tripdata_2024-08.parquet taxi_zone_lookup.csv
```

The default model is `claude-opus-5-6` (set `LLM_MODEL` to change it). Opus 5.6 requires 30-day data retention on your API account; under zero data retention, use `claude-opus-5-5`. Server-side refusal fallbacks are on.

## Run the evaluation

```bash
make eval        # the agent on your data: python -m eval.run_eval
make selftest    # grader self-tests on a synthetic fixture, no key needed
make test        # unit tests, no key or data needed
```

Results go to `results/` with every question's SQL, answer, expected rows and verdict.

| # | Question (short) | What it checks |
|---|---|---|
| 1 | Trips in the table | basic count |
| 2 | Total revenue, August 2024 | `total_amount`, not `fare_amount` |
| 3 | Busiest pickup borough | join to zones |
| 4 | Top 5 pickup zones | ranking, order matters |
| 5 | Average tip % on card trips | filter + ratio |
| 6 | Busiest pickup hour | time functions |
| 7 | Weekend vs weekday distance | grouping |
| 8 | Drop-offs at JFK | join on drop-off zone |
| 9 | Highest-revenue day | revenue + date |
| 10 | Share of solo riders | NULL handling |

Latest run on the real data: **10 / 10** (Dec 31, 2026, August 2024 TLC data, 2,979,183 trips, embedded chdb on my own Hetzner server). First run scored 7/10 exact with answers correct 10/10; the three misses returned extra rows or columns, fixed by a general prompt rule to return exactly what was asked and use LIMIT 1 for single-best questions, then rerun to 10/10.

## Limits
- One month and two tables. Single user, no auth layer in front.
- 10 questions is a smoke test, not a benchmark.

## Licence
MIT
