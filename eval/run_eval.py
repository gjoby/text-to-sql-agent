"""Run the 10-question evaluation.

    python -m eval.run_eval               # the real agent (needs a Claude credential)
    python -m eval.run_eval --oracle      # grader self-test: reference SQL as the "agent", must be 10/10
    python -m eval.run_eval --mutant      # grader self-test: the fare_amount bug, must fail the revenue questions

Writes results/<mode>-<UTC time>.json and prints a table.
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from taxi_sql_agent import warehouse
from taxi_sql_agent.agent import ask

from .grade import grade

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def _fmt_val(v):
    if isinstance(v, float):
        return f"{v:,.2f}"
    if isinstance(v, int):
        return f"{v:,}"
    return str(v)


def _scripted(item, wh, sql):
    """A stand-in agent that runs given SQL and writes the answer from its rows."""
    res = warehouse.run_readonly(wh, sql)
    answer = "; ".join(", ".join(_fmt_val(v) for v in r) for r in res.rows[:5])
    return {"question": item["question"], "answer": answer, "sql": sql, "stop": "scripted", "turns": 0,
            "executed": [{"sql": sql, "ok": True}], "columns": res.columns, "rows": res.rows, "error": None}


def main(argv=None):
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--oracle", action="store_true")
    mode.add_argument("--mutant", action="store_true")
    ap.add_argument("--only", help="comma-separated question ids")
    args = ap.parse_args(argv)

    items = json.loads((HERE / "questions.json").read_text())
    if args.only:
        keep = set(args.only.split(","))
        items = [i for i in items if i["id"] in keep]
    wh = warehouse.from_env()
    name = "oracle" if args.oracle else "mutant" if args.mutant else "agent"

    rows_out = []
    for item in items:
        ref = wh.query(item["reference_sql"])
        t0 = time.time()
        if args.oracle:
            out = _scripted(item, wh, item["reference_sql"])
        elif args.mutant:
            out = _scripted(item, wh, item["reference_sql"].replace("total_amount", "fare_amount"))
        else:
            out = ask(item["question"], wh)
        g = grade(item, ref.columns, ref.rows, out)
        g.update(seconds=round(time.time() - t0, 1), turns=out.get("turns"), stop=out.get("stop"),
                 question=item["question"], answer=out.get("answer"), sql=out.get("sql"),
                 expected=ref.rows[:5], got=out.get("rows", [])[:5])
        rows_out.append(g)
        print(f"{g['id']}  {'PASS' if g['pass'] else 'FAIL'}  sql_shown={g['sql_shown']}  "
              f"exact={g['exact_match']}  answer={g['answer_states_result']}  {g['seconds']}s")

    passed = sum(r["pass"] for r in rows_out)
    print(f"\n{name}: {passed}/{len(rows_out)} passed")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    (ROOT / "results").mkdir(exist_ok=True)
    path = ROOT / "results" / f"{name}-{stamp}.json"
    path.write_text(json.dumps({"mode": name, "passed": passed, "total": len(rows_out), "results": rows_out},
                               indent=2, default=str))
    print(f"wrote {path.relative_to(ROOT)}")
    return 0 if (passed == len(rows_out) or args.mutant) else 1


if __name__ == "__main__":
    raise SystemExit(main())
