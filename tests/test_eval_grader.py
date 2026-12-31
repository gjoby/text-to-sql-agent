import json
from pathlib import Path

from eval.grade import answer_states, grade, results_match
from eval.run_eval import _scripted

QUESTIONS = json.loads((Path(__file__).resolve().parent.parent / "eval" / "questions.json").read_text())


def test_ten_questions():
    assert len(QUESTIONS) == 10 and len({q["id"] for q in QUESTIONS}) == 10


def test_every_reference_query_runs(wh):
    for q in QUESTIONS:
        res = wh.query(q["reference_sql"])
        assert res.rows, q["id"]


def test_oracle_passes_all(wh):
    for q in QUESTIONS:
        ref = wh.query(q["reference_sql"])
        g = grade(q, ref.columns, ref.rows, _scripted(q, wh, q["reference_sql"]))
        assert g["pass"], (q["id"], g)


def test_fare_amount_bug_is_caught(wh):
    failed = []
    for q in QUESTIONS:
        if "total_amount" not in q["reference_sql"]:
            continue
        ref = wh.query(q["reference_sql"])
        g = grade(q, ref.columns, ref.rows, _scripted(q, wh, q["reference_sql"].replace("total_amount", "fare_amount")))
        if not g["pass"]:
            failed.append(q["id"])
    assert failed == ["q02", "q09"]


def test_sql_not_shown_fails(wh):
    q = QUESTIONS[0]
    ref = wh.query(q["reference_sql"])
    out = _scripted(q, wh, q["reference_sql"])
    out["sql"] = ""
    assert not grade(q, ref.columns, ref.rows, out)["pass"]


def test_sql_must_have_run(wh):
    q = QUESTIONS[0]
    ref = wh.query(q["reference_sql"])
    out = _scripted(q, wh, q["reference_sql"])
    out["executed"] = []          # the answer cites SQL the agent never actually ran
    assert not grade(q, ref.columns, ref.rows, out)["pass"]


def test_extra_columns_and_order():
    assert results_match([[1, "a"], [2, "b"]], [["b", 2, "x"], ["a", 1, "y"]])
    assert not results_match([[1, "a"], [2, "b"]], [["b", 1], ["a", 2]])
    assert not results_match([["x", 5], ["y", 3]], [["y", 3], ["x", 5]], order_matters=True)


def test_answer_must_state_values():
    assert answer_states("There were 2,979,183 trips.", [[2979183]])
    assert not answer_states("About 3 million trips.", [[2979183]])
    assert answer_states("Busiest day was August 9 with $3,100.50.", [["2024-08-09", 3100.5]])
