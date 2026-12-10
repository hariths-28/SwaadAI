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
