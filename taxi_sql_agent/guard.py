"""Read-only SQL guard.

The agent may only run one SELECT (or WITH ... SELECT) statement. The guard is
the first of three layers; the other two are a read-only database user and the
`readonly=1` setting that `wrap()` adds to every query, so the engine itself
refuses writes and table functions such as url() or s3().
"""
from __future__ import annotations

import re

MAX_ROWS = 200
MAX_SECONDS = 20

# Words that must never appear in agent SQL (as whole words, outside strings).
_FORBIDDEN = {
    "insert", "update", "delete", "alter", "drop", "create", "truncate", "rename",
    "attach", "detach", "optimize", "system", "kill", "grant", "revoke", "set",
    "settings", "exchange", "move", "outfile", "backup", "restore",
}
# Table functions that reach outside the database.
_FORBIDDEN_FUNCS = re.compile(
    r"\b(url|file|s3|s3cluster|gcs|azureblobstorage|hdfs|remote|remotesecure|cluster|"
    r"mysql|postgresql|jdbc|odbc|mongodb|redis|executable|input)\s*\(",
    re.IGNORECASE,
)


class UnsafeSQL(ValueError):
    """Raised when SQL is not a single read-only query."""


def _strip(sql: str) -> str:
    """Remove comments and string literals so keyword checks can't be fooled."""
    sql = re.sub(r"--[^\n]*", " ", sql)
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    sql = re.sub(r"'(?:[^'\\]|\\.)*'", "''", sql)
    return sql


def check(sql: str) -> str:
    """Return the cleaned SQL, or raise UnsafeSQL with a reason the model can read."""
    if not sql or not sql.strip():
        raise UnsafeSQL("empty query")
    text = sql.strip().rstrip(";").strip()
    bare = _strip(text)
    if ";" in bare:
        raise UnsafeSQL("only one statement is allowed")
    first = bare.strip().split(None, 1)[0].lower()
    if first not in ("select", "with"):
        raise UnsafeSQL("only SELECT or WITH ... SELECT queries are allowed")
    words = {w.lower() for w in re.findall(r"[A-Za-z_]+", bare)}
    bad = sorted(words & _FORBIDDEN)
    if bad:
        raise UnsafeSQL(f"forbidden keyword(s): {', '.join(bad)}")
    if _FORBIDDEN_FUNCS.search(bare):
        raise UnsafeSQL("table functions that read outside the database are not allowed")
    return text


def wrap(sql: str, max_rows: int = MAX_ROWS, max_seconds: int = MAX_SECONDS) -> str:
    """Cap rows and time, and make the engine itself read-only for this query."""
    safe = check(sql)
    return (
        f"SELECT * FROM (\n{safe}\n) LIMIT {max_rows + 1} "
        f"SETTINGS max_execution_time={max_seconds}, readonly=1"
    )
