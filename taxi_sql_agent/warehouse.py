"""Warehouse backends: ClickHouse over HTTP(S), or chdb (embedded ClickHouse).

Both speak the same ClickHouse SQL, so the agent, the evaluation and the
reference queries run unchanged on a laptop file or on ClickHouse Cloud.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Protocol

from . import guard


@dataclass
class Result:
    columns: list[str]
    rows: list[list[Any]]
    truncated: bool = False
    meta: dict = field(default_factory=dict)


class Warehouse(Protocol):
    database: str

    def query(self, sql: str) -> Result:  # trusted SQL (setup, reference queries)
        ...


def run_readonly(wh: Warehouse, sql: str, max_rows: int = guard.MAX_ROWS) -> Result:
    """Run agent SQL through the guard, with row and time caps."""
    res = wh.query(guard.wrap(sql, max_rows=max_rows))
    if len(res.rows) > max_rows:
        res.rows = res.rows[:max_rows]
        res.truncated = True
    return res


class ChdbWarehouse:
    """Embedded ClickHouse in a local folder. No server needed."""

    def __init__(self, path: str | None = None, database: str = "nyc_taxi"):
        from chdb import session  # imported here so the ClickHouse path doesn't need chdb

        self.path = path or os.environ.get("CHDB_PATH", "./.chdb")
        self.database = database
        self._s = session.Session(self.path)
        self._s.query(f"CREATE DATABASE IF NOT EXISTS {database}")
        self._s.query(f"USE {database}")

    def query(self, sql: str) -> Result:
        out = self._s.query(sql, "JSONCompact")
        text = str(out).strip()
        if not text:
            return Result([], [])
        payload = json.loads(text)
        return Result([m["name"] for m in payload["meta"]], payload["data"])

    def execute(self, sql: str) -> None:
        self._s.query(sql)


class ClickHouseWarehouse:
    """ClickHouse server or ClickHouse Cloud via clickhouse-connect (HTTP, 8443 for TLS)."""

    def __init__(self, database: str | None = None):
        import clickhouse_connect

        self.database = database or os.environ.get("CLICKHOUSE_DATABASE", "nyc_taxi")
        self._c = clickhouse_connect.get_client(
            host=os.environ["CLICKHOUSE_HOST"],
            port=int(os.environ.get("CLICKHOUSE_PORT", "8443")),
            username=os.environ.get("CLICKHOUSE_USER", "default"),
            password=os.environ.get("CLICKHOUSE_PASSWORD", ""),
            database=self.database,
            secure=os.environ.get("CLICKHOUSE_SECURE", "true").lower() == "true",
        )

    def query(self, sql: str) -> Result:
        r = self._c.query(sql)
        return Result(list(r.column_names), [list(row) for row in r.result_rows])

    def execute(self, sql: str) -> None:
        self._c.command(sql)


def from_env() -> Warehouse:
    kind = os.environ.get("WAREHOUSE", "chdb").lower()
    if kind == "clickhouse":
        return ClickHouseWarehouse()
    if kind == "chdb":
        return ChdbWarehouse()
    raise ValueError(f"WAREHOUSE must be 'clickhouse' or 'chdb', not {kind!r}")
