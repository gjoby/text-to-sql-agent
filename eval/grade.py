"""Grading rule: a question passes only if all three hold.

1. sql_shown:   the agent submitted the SQL behind its answer, and that SQL ran in the session.
2. exact_match: the rows that SQL returns match the reference query's rows exactly
                (numbers compared at 2 decimals; every reference column must appear in the
                agent's result; row order checked only when the question asks for a ranking).
3. answer_states_result: the written answer states every value of the reference result.

Expected rows come from the reference SQL run on the same database, so the eval is
an execution-match test, not a judgment call by another model.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal
from itertools import product
from typing import Any


def _norm(v: Any) -> Any:
    if v is None:
        return None
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, (int, float, Decimal)):
        return round(float(v), 2)
    if isinstance(v, (datetime, date)):
        return v.isoformat()[:10] if isinstance(v, date) and not isinstance(v, datetime) else v.isoformat()
    s = str(v).strip()
    if re.fullmatch(r"-?\d+(\.\d+)?", s):
        return round(float(s), 2)
    return s.lower()


def results_match(ref_rows, agent_rows, order_matters: bool = False) -> bool:
    """Every reference column must map to a distinct agent column with the same values, row for row."""
    if len(ref_rows) != len(agent_rows):
        return False
    if not ref_rows:
        return True
    n_ref, n_agent = len(ref_rows[0]), len(agent_rows[0])
    ref = [tuple(_norm(v) for v in r) for r in ref_rows]
    agent = [tuple(_norm(v) for v in r) for r in agent_rows]
    key = repr
    # candidate agent columns for each reference column (same multiset of values)
    cands = []
    for i in range(n_ref):
        col = sorted((r[i] for r in ref), key=key)
        cands.append([j for j in range(n_agent) if sorted((r[j] for r in agent), key=key) == col])
        if not cands[-1]:
            return False
    for combo in product(*cands):
        if len(set(combo)) != n_ref:
            continue
        proj = [tuple(r[j] for j in combo) for r in agent]
        if order_matters and proj == ref:
            return True
        if not order_matters and sorted(proj, key=key) == sorted(ref, key=key):
            return True
    return False


def _numbers(text: str) -> list[float]:
    return [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", text.replace(",", ""))]


def _value_in(answer: str, v: Any) -> bool:
    if v is None:
        return True
    if isinstance(v, (int, float, Decimal)) and not isinstance(v, bool):
        target = round(float(v), 2)
        return any(abs(round(n, 2) - target) < 0.006 for n in _numbers(answer))
    if isinstance(v, (date, datetime)) or re.fullmatch(r"\d{4}-\d{2}-\d{2}.*", str(v)):
        d = v if isinstance(v, (date, datetime)) else date.fromisoformat(str(v)[:10])
        forms = [d.isoformat()[:10], f"{d:%B} {d.day}", f"{d:%b} {d.day}", f"{d.month}/{d.day}"]
        return any(f.lower() in answer.lower() for f in forms)
    s = str(v).strip()
    if re.fullmatch(r"-?\d+(\.\d+)?", s):
        return _value_in(answer, float(s))
    return s.lower() in answer.lower()


def answer_states(answer: str, ref_rows: list[list[Any]]) -> bool:
    """Every value in the reference result (first 5 rows) must appear in the written answer."""
    if not ref_rows:
        return False
    return all(_value_in(answer or "", v) for row in ref_rows[:5] for v in row)


def grade(item: dict, ref_cols: list[str], ref_rows: list[list[Any]], out: dict) -> dict:
    sql = (out.get("sql") or "").strip()
    ran = any(e.get("ok") and e.get("sql", "").strip().rstrip(";") == sql.rstrip(";") for e in out.get("executed", []))
    sql_shown = bool(sql) and ran and out.get("error") is None
    exact = sql_shown and results_match(ref_rows, out.get("rows", []), item.get("order_matters", False))
    states = answer_states(out.get("answer", ""), ref_rows)
    return {
        "id": item["id"],
        "pass": bool(sql_shown and exact and states),
        "sql_shown": sql_shown,
        "exact_match": bool(exact),
        "answer_states_result": states,
    }
