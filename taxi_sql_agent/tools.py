"""The four tools the model can call. Three read the warehouse; one submits the answer."""
from __future__ import annotations

import json
import re
from typing import Any

from . import guard
from .warehouse import Warehouse, run_readonly

TOOLS: list[dict] = [
    {
        "name": "list_tables",
        "description": "List the tables in the taxi database with their row counts.",
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
        "strict": True,
    },
    {
        "name": "describe_table",
        "description": "Show the columns and types of one table, plus three sample rows.",
        "input_schema": {
            "type": "object",
            "properties": {"table": {"type": "string", "description": "Table name, e.g. trips"}},
            "required": ["table"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "name": "run_readonly_sql",
        "description": (
            "Run one read-only ClickHouse SELECT query and get up to 200 rows back. "
            "Writes, SETTINGS clauses, multiple statements and table functions such as url() are refused."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"sql": {"type": "string", "description": "A single SELECT or WITH ... SELECT query"}},
            "required": ["sql"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "name": "submit_answer",
        "description": (
            "Finish: give the plain-English answer and the exact SQL query that produced it. "
            "Call this once, after the SQL has run successfully with run_readonly_sql."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "answer": {"type": "string", "description": "One or two sentences with the numbers"},
                "sql": {"type": "string", "description": "The SQL behind the answer, exactly as run"},
            },
            "required": ["answer", "sql"],
            "additionalProperties": False,
        },
        "strict": True,
    },
]

_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _fmt(res, limit: int = 50) -> str:
    rows = res.rows[:limit]
    out = {"columns": res.columns, "rows": rows, "row_count": len(res.rows)}
    if res.truncated or len(res.rows) > limit:
        out["note"] = "more rows exist; aggregate or add LIMIT"
    return json.dumps(out, default=str)


def run_tool(wh: Warehouse, name: str, args: dict[str, Any]) -> tuple[str, bool]:
    """Run a warehouse tool. Returns (content, is_error)."""
    try:
        if name == "list_tables":
            res = wh.query(
                "SELECT name, total_rows FROM system.tables "
                f"WHERE database = '{wh.database}' ORDER BY name"
            )
            return _fmt(res), False
        if name == "describe_table":
            table = str(args.get("table", ""))
            if not _NAME.match(table):
                return "Error: table must be a plain table name", True
            cols = wh.query(
                "SELECT name, type FROM system.columns "
                f"WHERE database = '{wh.database}' AND table = '{table}' ORDER BY position"
            )
            if not cols.rows:
                return f"Error: no table named {table}", True
            sample = wh.query(f"SELECT * FROM {wh.database}.{table} LIMIT 3")
            return json.dumps({"columns": cols.rows, "sample": sample.rows}, default=str), False
        if name == "run_readonly_sql":
            res = run_readonly(wh, str(args.get("sql", "")))
            return _fmt(res), False
        return f"Error: unknown tool {name}", True
    except guard.UnsafeSQL as e:
        return f"Refused: {e}", True
    except Exception as e:  # database errors go back to the model so it can fix the query
        msg = str(e).splitlines()[0][:400]
        return f"Error: {msg}", True
