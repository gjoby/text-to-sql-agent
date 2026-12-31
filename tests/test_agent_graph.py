"""The LangGraph loop with a scripted stand-in for Claude, so it runs with no API key."""
from types import SimpleNamespace as NS

from eval.grade import grade
from taxi_sql_agent.agent import ask

SQL = "SELECT count() AS trips FROM trips"


def _tool(id_, name, inp):
    return NS(type="tool_use", id=id_, name=name, input=inp)


class FakeClient:
    """Returns one scripted response per call, and records what it was sent."""

    def __init__(self, script):
        self.script, self.calls = list(script), []
        self.beta = NS(messages=NS(create=self._create))

    def _create(self, **kw):
        self.calls.append(kw)
        return self.script.pop(0)


def test_full_loop_passes_grading(wh):
    n = wh.query(SQL).rows[0][0]
    client = FakeClient([
        NS(stop_reason="tool_use", content=[_tool("t1", "describe_table", {"table": "trips"})]),
        NS(stop_reason="tool_use", content=[_tool("t2", "run_readonly_sql", {"sql": SQL})]),
        NS(stop_reason="tool_use", content=[_tool("t3", "submit_answer", {"answer": f"There are {n:,} trips.", "sql": SQL})]),
    ])
    out = ask("How many trips are in the trips table?", wh, client=client, model="test", effort="low")
    assert out["stop"] == "submitted" and out["rows"] == [[n]]
    # every tool result went back to the model in the next request
    sent = client.calls[2]["messages"][-1]["content"][0]
    assert sent["type"] == "tool_result" and str(n) in sent["content"]
    q = {"id": "q01", "question": "", "reference_sql": SQL}
    assert grade(q, ["trips"], [[n]], out)["pass"]


def test_unsafe_sql_goes_back_as_an_error(wh):
    client = FakeClient([
        NS(stop_reason="tool_use", content=[_tool("t1", "run_readonly_sql", {"sql": "DROP TABLE trips"})]),
        NS(stop_reason="end_turn", content=[NS(type="text", text="I can't do that.")]),
    ])
    out = ask("Delete the trips table", wh, client=client, model="test")
    result = client.calls[1]["messages"][-1]["content"][0]
    assert result["is_error"] and result["content"].startswith("Refused")
    assert out["executed"] == [{"sql": "DROP TABLE trips", "ok": False}]
    assert wh.query(SQL).rows[0][0] > 0


def test_refusal_stops_cleanly(wh):
    client = FakeClient([NS(stop_reason="refusal", content=[])])
    out = ask("anything", wh, client=client, model="test")
    assert out["stop"] == "refusal" and out["sql"] == "" and out["rows"] == []


def test_turn_cap(wh, monkeypatch):
    import taxi_sql_agent.agent as a
    monkeypatch.setattr(a, "MAX_TURNS", 3)
    loop = [NS(stop_reason="tool_use", content=[_tool(f"t{i}", "list_tables", {})]) for i in range(5)]
    out = a.ask("loop forever", wh, client=FakeClient(loop), model="test")
    assert out["turns"] == 3 and out["stop"] == "max_turns"
