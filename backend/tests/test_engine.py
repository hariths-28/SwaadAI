"""Engine tests with a scripted fake LLM. Owner: P2."""
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app import llm
from app.agent import loop, registry, store
from app.agent.db import Base
from app.agent.models import TraceEvent
from app.contracts import GuardrailBlock, LLMReply, ToolCall, ToolContext, ToolSpec


@pytest.fixture(autouse=True)
def db(monkeypatch, tmp_path):
    import app.agent.models  # noqa: F401
    eng = create_engine(f"sqlite:///{tmp_path/'t.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(eng)
    Session = sessionmaker(eng, expire_on_commit=False)
    monkeypatch.setattr(store, "SessionLocal", Session)
    yield Session


def _obj(p): return {"type": "object", "properties": {}, **p}


def _blocked(ctx): raise GuardrailBlock("OVER_LIMIT", "₹1,080 is above the ₹800 limit")
def _say(ctx, text_hi): return {"ok": True}


TOOLS = [
    ToolSpec("get_x", "read", _obj({}), lambda ctx: {"ok": True, "x": 1}, "read", ("ops",), "P4"),
    ToolSpec("place", "gated", _obj({}), _blocked, "gated", ("ops",), "P4"),
    ToolSpec("ask", "wait", _obj({}), lambda ctx: {"ok": True}, "wait", ("ops",), "P3", wait_for="call"),
    ToolSpec("finish", "end", _obj({"properties": {"summary_en": {"type": "string"}}}),
             lambda ctx, summary_en: {"ok": True, "summary": summary_en}, "terminal", ("ops",), "P2"),
    ToolSpec("say", "speak", _obj({"properties": {"text_hi": {"type": "string"}}}), _say, "terminal", ("call",), "P3"),
]


def script(monkeypatch, steps):
    """steps: list of (text, [(tool, args)...]). Each LLM call pops the next step."""
    it = iter(steps)
    n = {"i": 0}

    def fake(messages, tools, model=None, temperature=0.2):
        text, calls = next(it)
        n["i"] += 1
        tcs = [ToolCall(id=f"c{n['i']}_{j}", name=nm, args=a) for j, (nm, a) in enumerate(calls)]
        raw = {"role": "assistant", "content": text}
        if tcs:
            raw["tool_calls"] = [{"id": t.id, "type": "function",
                                  "function": {"name": t.name, "arguments": "{}"}} for t in tcs]
        return LLMReply(text=text, tool_calls=tcs, raw_message=raw, usage={"total_tokens": 10})
    monkeypatch.setattr(llm, "chat_with_tools", fake)
    monkeypatch.setattr(registry, "_cache", TOOLS)


def new_run(agent="ops"):
    ctx = ToolContext(run_id=0, root_run_id=0, agent=agent)
    return loop.start_run(agent, "sys", "goal", ctx)


def kinds(db, run_id):
    with db() as s:
        return [e.kind for e in s.scalars(select(TraceEvent).where(TraceEvent.root_run_id == run_id).order_by(TraceEvent.id))]


def test_read_then_finish(monkeypatch, db):
    script(monkeypatch, [("check", [("get_x", {})]), ("", [("finish", {"summary_en": "all good"})])])
    rid = new_run()
    assert loop.run_agent(rid) == "DONE"
    run = store.load(rid)
    assert run["summary"] == "all good" and run["llm_calls"] == 2 and run["tokens"] == 20
    assert kinds(db, rid) == ["start", "thought", "tool_call", "tool_result", "tool_call", "tool_result", "done"]


def test_wait_resume_finish(monkeypatch, db):
    script(monkeypatch, [("", [("ask", {})]), ("", [("finish", {"summary_en": "done"})])])
    rid = new_run()
    assert loop.run_agent(rid) == "WAITING"
    assert store.load(rid)["wait_for"] == "call"
    assert store.find_waiting("ops", "call") == rid
    loop.resume_agent(rid, {"ok": True, "status": "COMPLETED"}, background=False)
    run = store.load(rid)
    assert run["status"] == "DONE"
    assert any(m["role"] == "tool" and "COMPLETED" in m["content"] for m in run["messages"])
    assert "wait" in kinds(db, rid) and "resume" in kinds(db, rid)


def test_guardrail_block_is_logged_and_fed_back(monkeypatch, db):
    script(monkeypatch, [("", [("place", {})]), ("", [("finish", {"summary_en": "asked family"})])])
    rid = new_run()
    assert loop.run_agent(rid) == "DONE"
    assert "blocked" in kinds(db, rid)
    assert any("OVER_LIMIT" in m.get("content", "") for m in store.load(rid)["messages"] if m["role"] == "tool")


def test_unknown_tool_and_bad_args_do_not_crash(monkeypatch, db):
    script(monkeypatch, [("", [("nope", {})]), ("", [("get_x", {"bogus": 1})]),
                         ("", [("finish", {"summary_en": "ok"})])])
    rid = new_run()
    assert loop.run_agent(rid) == "DONE"


def test_say_pauses_call_run_waiting_for_cook(monkeypatch, db):
    script(monkeypatch, [("", [("say", {"text_hi": "नमस्ते"})])])
    rid = new_run("call")
    assert loop.run_agent(rid) == "WAITING"
    assert store.load(rid)["wait_for"] == "cook"


def test_step_limit_fails_run(monkeypatch, db):
    script(monkeypatch, [("", [("get_x", {})])] * 5)
    rid = new_run()
    assert loop.run_agent(rid, max_steps=3) == "FAILED"


# ------------------------------------------------------------------ mock LLM end to end
def _ops_tools(action="auto", call_status="COMPLETED"):
    st = {"placed": 0}

    def build(ctx, horizon_days=7): return {"ok": True, "draft_id": 7, "lines": [{"item_id": "atta"}], "total_inr": 420}
    def evalo(ctx, draft_id): return {"ok": True, "action": action, "total_inr": 420 if action == "auto" else 1080,
                                      "reason_code": "OK" if action == "auto" else "OVER_LIMIT", "reason_text": "r"}
    def place(ctx, draft_id): st["placed"] += 1; return {"ok": True, "status": "PLACED", "total_inr": 420}
    P = {"type": "object", "properties": {}}
    return st, [
        ToolSpec("get_household", "d", P, lambda ctx: {"ok": True}, "read", ("ops",), "P4"),
        ToolSpec("get_pantry_status", "d", P, lambda ctx: {"ok": True, "items": [
            {"item_id": "atta", "days_left": 1}, {"item_id": "rice", "days_left": 9}]}, "read", ("ops",), "P4"),
        ToolSpec("get_budget_status", "d", P, lambda ctx: {"ok": True}, "read", ("ops",), "P4"),
        ToolSpec("start_cook_call", "d", P, lambda ctx, focus_item_ids: {"ok": True}, "wait", ("ops",), "P3", wait_for="call"),
        ToolSpec("schedule_retry_call", "d", P, lambda ctx, after_minutes: {"ok": True}, "wait", ("ops",), "P3", wait_for="call"),
        ToolSpec("build_reorder", "d", P, build, "act", ("ops",), "P4"),
        ToolSpec("evaluate_order", "d", P, evalo, "read", ("ops",), "P4"),
        ToolSpec("place_order", "d", P, place, "gated", ("ops",), "P4"),
        ToolSpec("request_family_approval", "d", P, lambda ctx, draft_id, message: {"ok": True}, "wait", ("ops",), "P4", wait_for="family"),
        ToolSpec("notify_family", "d", P, lambda ctx, message, kind="info": {"ok": True}, "act", ("ops",), "P4"),
        ToolSpec("finish", "d", P, lambda ctx, summary_en, summary_hi=None: {"ok": True, "summary": summary_en}, "terminal", ("ops",), "P2"),
    ]


def _mock(monkeypatch, tools):
    from app.agent import fake_llm
    monkeypatch.setattr(llm, "chat_with_tools", fake_llm.chat_with_tools)
    monkeypatch.setattr(registry, "_cache", tools)


def test_mock_auto_order(monkeypatch, db):
    st, tools = _ops_tools("auto")
    _mock(monkeypatch, tools)
    rid = new_run()
    assert loop.run_agent(rid) == "WAITING"                      # waiting for the call
    loop.resume_agent(rid, {"status": "COMPLETED"}, background=False)
    run = store.load(rid)
    assert run["status"] == "DONE" and st["placed"] == 1 and "420" in run["summary"]


def test_mock_approval_then_order(monkeypatch, db):
    st, tools = _ops_tools("ask_family")
    _mock(monkeypatch, tools)
    rid = new_run()
    loop.run_agent(rid)
    loop.resume_agent(rid, {"status": "COMPLETED"}, background=False)
    assert store.load(rid)["wait_for"] == "family" and st["placed"] == 0
    loop.resume_agent(rid, {"ok": True, "approved": True, "comment": None}, background=False)
    assert store.load(rid)["status"] == "DONE" and st["placed"] == 1


def test_mock_rejection_places_nothing(monkeypatch, db):
    st, tools = _ops_tools("ask_family")
    _mock(monkeypatch, tools)
    rid = new_run()
    loop.run_agent(rid)
    loop.resume_agent(rid, {"status": "COMPLETED"}, background=False)
    loop.resume_agent(rid, {"ok": True, "approved": False, "comment": "abhi nahi"}, background=False)
    run = store.load(rid)
    assert run["status"] == "DONE" and st["placed"] == 0 and "rejected" in run["summary"]


def test_mock_missed_call_retries_once_then_notifies(monkeypatch, db):
    st, tools = _ops_tools("auto")
    _mock(monkeypatch, tools)
    rid = new_run()
    loop.run_agent(rid)
    loop.resume_agent(rid, {"status": "MISSED"}, background=False)       # first call missed -> retry
    assert store.load(rid)["status"] == "WAITING"
    loop.resume_agent(rid, {"status": "MISSED"}, background=False)       # retry missed -> notify + finish
    run = store.load(rid)
    assert run["status"] == "DONE" and st["placed"] == 0


def test_mock_proposes_rule_from_family_preference():
    from app.agent import fake_llm
    assert fake_llm._preference("is hafte paneer mat lena") == "paneer"
    assert fake_llm._preference("abhi nahi, weekend pe lenge") is None      # no item named
    assert fake_llm._preference(None) is None


def test_mock_call_passes_cook_leave_note_to_end_call():
    from app.agent import fake_llm
    said = [{"role": "tool", "content": '{"cook_said": "dal khatam, aur kal main nahi aaungi"}'}]
    assert "kal main nahi aaungi" in fake_llm._cook_note(said)
    assert fake_llm._cook_note([{"role": "tool", "content": '{"cook_said": "atta thoda sa hai"}'}]) is None
