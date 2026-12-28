import copy

import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from evals.run import evaluate, score
from radar import agent, gate, history, rules
from radar.run import scan
from radar.sprint import from_upload, list_sprints, load_real, load_sprint, privacy_problems

GOOD = dict(signal="hidden_blocker", items=["CHK-1"], why="No reply from the carrier.",
            question="Who else can reach the carrier?",
            evidence=[dict(source="N3", quote="Still nothing back from the carrier on CHK-1.")])


class Script(GenericFakeChatModel):
    """A stand-in model that replays fixed tool calls. It tests the wiring, not AI quality."""
    def bind_tools(self, tools, **kw):
        return self


def script(*calls):
    turns = [AIMessage("", tool_calls=[dict(name=n, args=a, id=str(i))]) for i, (n, a) in enumerate(calls)]
    return Script(messages=iter(turns + [AIMessage("Done.")]))


def proposal(**kw):
    r = dict(signal="hidden_blocker", items=["CHK-1"], why="No reply yet.", question="Who can help?",
             source="N3", quote="Still nothing back from the carrier")
    return "propose_risk", r | kw


def test_gate_accepts_grounded_risk():
    assert gate.check(load_sprint("SPR-04"), GOOD) == []


@pytest.mark.parametrize("change, reason", [
    (dict(items=["CHK-99"]), "not in this sprint"),
    (dict(items=["CHK-4"]), "already done"),
    (dict(items=[]), "at least one ticket"),
    (dict(items=["CHK-3"]), "no quoted note is about"),
    (dict(evidence=[dict(source="N3", quote="The carrier has gone bankrupt")]), "not in N3"),
    (dict(evidence=[dict(source="N3", quote="CHK-1")]), "at least 12"),
    (dict(evidence=[dict(source="N77", quote="Still nothing back")]), "does not exist"),
    (dict(evidence=[]), "stand-up note"),
    (dict(evidence=[dict(source="CHK-1", quote="Delivery date service")]), "stand-up note"),
    (dict(signal="wip_over_limit"), "board signals"),
    (dict(question="Chase them."), "question mark"),
    (dict(why="Dev-1 is careless."), "never blame"),
])
def test_gate_rejects(change, reason):
    assert any(reason in p for p in gate.check(load_sprint("SPR-04"), copy.deepcopy(GOOD) | change))


def test_agent_runs_through_mcp_and_gate():
    got = agent.investigate(load_sprint("SPR-04"), script(
        ("sprint_overview", dict(sprint_id="UPLOAD")), ("standup_notes", dict(sprint_id="UPLOAD", ticket="CHK-1")),
        proposal(quote="made up quote here"), proposal(), proposal()))
    assert [r["items"] for r in got["risks"]] == [["CHK-1"]]
    assert "not in N3" in got["rejected"][0]["problems"][0]
    assert got["rejected"][1]["problems"] == ["already proposed"]
    assert len(got["steps"]) == 5


def test_agent_cannot_hide_board_risks():
    s = load_sprint("SPR-08")
    assert [r["signal"] for r in scan(s, True, script())["risks"]] == ["ageing_work"]


def test_agent_stops_at_step_limit():
    calls = [("standup_notes", dict(sprint_id="UPLOAD"))] * 20
    assert agent.investigate(load_sprint("SPR-04"), script(*calls), max_steps=6)["stopped"]


def test_agent_needs_configuration(monkeypatch):
    monkeypatch.delenv("RADAR_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="RADAR_API_KEY"):
        agent.model_from_env()


@pytest.mark.parametrize("sid", ["SPR-02", "SPR-03", "SPR-09"])
def test_quiet_on_healthy_sprints(sid):
    assert scan(load_sprint(sid))["risks"] == []


def test_board_rules_match_planted_risks():
    t = evaluate()["totals"]["board"]
    assert (t["caught"], t["missed"], t["wrong"]) == (t["planted"], 0, 0)


def test_score_counts_misses_and_wrong_flags():
    want = [dict(signal="blocked", items=["A-1"])]
    assert score(want, [dict(signal="blocked", items=["A-2"])]) == (0, want, [dict(signal="blocked", items=["A-2"])])


def test_every_sample_loads():
    assert len([rules.board_signals(load_sprint(i)) for i in list_sprints()]) == 12


CSV = "key,title,status,points,role,days_in_status,blocked\nA-1,Login,In Progress,3,Dev-1,2,yes\n"


def test_upload():
    s = from_upload(CSV, "Day 3, Dev-1: Waiting for the vendor", "Goal", 4, 10, 5, 5)
    assert s["notes"][0]["day"] == 3 and scan(s)["risks"][0]["signal"] == "blocked"


@pytest.mark.parametrize("board, notes, msg", [
    ("key,title\nA-1,x\n", "", "needs these columns"), ("", "", "needs these columns"),
    (CSV.replace(",3,", ",three,"), "", "row 2"), (CSV, "no day here", "Could not read")])
def test_upload_errors(board, notes, msg):
    with pytest.raises(ValueError, match=msg):
        from_upload(board, notes, "", 1, 10, 5, 5)


def test_real_sprint_shows_nothing_started_and_no_one_person_noise():
    assert [r["signal"] for r in scan(load_real())["risks"]] == ["nothing_started"]
    assert not privacy_problems(str(load_real()))


def test_privacy_net():
    assert privacy_problems("mail sam@example.com") and privacy_problems("4111 1111 1111 1111")
    assert privacy_problems("password: hunter2") and not privacy_problems("Dev-1 finished PAY-210")


def test_history():
    assert history.similar("vendor has not answered about keys")[0]["id"] == "H2"
    assert history.similar("zebra") == []


def test_app(monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.delenv("RADAR_API_KEY", raising=False)
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    at.button[0].click().run()
    assert not at.exception and any("PAY-217" in m.value for m in at.markdown)
    next(b for b in at.button if b.label == "Raise it").click().run()
    assert not at.exception and at.session_state.log[0]["decision"] == "Raise it"
