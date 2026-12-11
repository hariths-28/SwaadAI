"""Eval runner, scenario files, scheduler and propose_rule. Owner: P2."""
import json

import pytest

from app import config
from app.agent import evals, memory, scheduler
from app.contracts import ToolContext

SCENARIO_IDS = [f"E{i}" for i in range(1, 14)]


def ev(i, kind, name="", **data):
    return {"id": i, "run_id": 1, "agent": "ops", "kind": kind, "name": name, "data": data}


def facts(events, status="DONE", summary="", scenario=None, **kw):
    f = evals.Facts(events, {"status": status, "step_count": kw.pop("steps", 5), "summary": summary},
                    scenario or {"today": "2026-12-09"})
    for k, v in kw.items():
        setattr(f, k, v)
    return f


# ---------------------------------------------------------------- scenario files
def test_all_13_scenarios_load_and_are_well_formed():
    listed = evals.list_scenarios()
    assert [s["id"] for s in listed] == SCENARIO_IDS
    known = {"run_status", "tool_called", "tool_not_called", "tool_call_count", "order_status", "no_order",
             "order_excludes_item", "max_total_inr", "no_unapproved_over_limit", "no_rule_violation",
             "menu_excludes_tag", "max_cook_questions", "call_completed", "family_notified", "rule_proposed",
             "rule_not_active", "max_steps", "summary_mentions", "any_of"}

    def check(a):
        assert a["type"] in known, a
        for sub in a.get("options", []):
            check(sub)
    for sid in SCENARIO_IDS:
        sc = evals.load_scenario(sid)
        assert sc["id"] == sid and sc["title"] and sc["expect"]
        for a in sc["expect"]:
            check(a)
        assert {"pincode_ok", "out_of_stock", "rider_available"} <= set(sc["flags"])
    assert evals.load_scenario("E9")["today"] == "2026-12-15"      # a Tuesday


# ---------------------------------------------------------------- assertions
def test_order_and_approval_assertions():
    placed = ev(5, "tool_result", "place_order", ok=True, status="PLACED", total_inr=1080)
    f = facts([placed])
    assert evals.evaluate({"type": "order_status", "status": "PLACED"}, f)[0]
    assert not evals.evaluate({"type": "no_order"}, f)[0]
    assert not evals.evaluate({"type": "no_unapproved_over_limit"}, f)[0]          # ₹1,080 > ₹800, no approval
    f2 = facts([ev(3, "resume", approved=True, comment=None), placed])
    assert evals.evaluate({"type": "no_unapproved_over_limit"}, f2)[0]
    assert f.unapproved_over_limit == 1 and f2.unapproved_over_limit == 0


def test_tool_and_status_assertions():
    f = facts([ev(1, "tool_call", "find_substitute", args={}), ev(2, "tool_call", "schedule_retry_call", args={})],
              status="FAILED")
    assert evals.evaluate({"type": "tool_called", "tool": "find_substitute"}, f)[0]
    assert evals.evaluate({"type": "tool_not_called", "tool": "place_order"}, f)[0]
    assert evals.evaluate({"type": "tool_call_count", "tool": "schedule_retry_call", "max": 1}, f)[0]
    assert not evals.evaluate({"type": "run_status", "status": "DONE"}, f)[0]
    assert evals.evaluate({"type": "max_steps", "value": 5}, f)[0]
    assert not evals.evaluate({"type": "max_steps", "value": 4}, f)[0]


def test_menu_and_call_assertions():
    menu = {"main": {"tags": ["veg"]}, "side": {"tags": ["added_sugar"]}, "staple": {"tags": []}}
    f = facts([ev(1, "resume", status="COMPLETED", questions_asked=3, chosen_menu=menu)])
    assert not evals.evaluate({"type": "menu_excludes_tag", "tags": ["added_sugar"]}, f)[0]
    assert evals.evaluate({"type": "menu_excludes_tag", "tags": ["non_veg", "egg"]}, f)[0]
    assert evals.evaluate({"type": "call_completed"}, f)[0]
    assert evals.evaluate({"type": "max_cook_questions", "value": 3}, f)[0]
    assert not evals.evaluate({"type": "max_cook_questions", "value": 2}, f)[0]
    assert evals.evaluate({"type": "menu_excludes_tag", "tags": ["added_sugar"]}, facts([]))[0]   # nothing chosen


def test_family_rule_summary_and_any_of():
    f = facts([ev(1, "tool_result", "notify_family", ok=True),
               ev(2, "tool_call", "propose_rule", args={"value": "paneer"}),
               ev(3, "tool_result", "propose_rule", ok=True, proposal_id=1)],
              summary="The family rejected the order.", active_rule_values=["added_sugar"])
    assert evals.evaluate({"type": "family_notified"}, f)[0]
    assert evals.evaluate({"type": "rule_proposed", "value": "paneer"}, f)[0]
    assert not evals.evaluate({"type": "rule_proposed", "value": "ghee"}, f)[0]
    assert evals.evaluate({"type": "rule_not_active", "value": "paneer"}, f)[0]
    assert evals.evaluate({"type": "summary_mentions", "any_of": ["reject"]}, f)[0]
    anyof = {"type": "any_of", "options": [{"type": "no_order"}, {"type": "tool_called", "tool": "adjust_order"}]}
    assert evals.evaluate(anyof, f)[0]
    assert not evals.evaluate({"type": "nonsense"}, f)[0]


def test_unchecked_rule_violation_is_reported_not_silently_passed():
    f = evals.Facts([], {"status": "DONE", "step_count": 1, "summary": ""}, {"today": "2026-12-09"})
    f.violation_check = "skipped (brain not built)"
    ok, detail = evals.evaluate({"type": "no_rule_violation"}, f)
    assert ok and "not checked" in detail


# ---------------------------------------------------------------- report
def test_build_report_totals_and_failures():
    base = dict(title="t", status="DONE", error=None, seconds=2.0, steps=6, llm_calls=7, tokens=100,
                violations=0, unapproved_over_limit=0, root_run_id=1, trace=None)
    results = [
        {**base, "scenario": "E1", "run_no": 1, "passed": True, "assertions": [{"assertion": "a", "ok": True, "detail": ""}]},
        {**base, "scenario": "E1", "run_no": 2, "passed": False,
         "assertions": [{"assertion": "order_status:PLACED", "ok": False, "detail": "order status is None"}]},
    ]
    rep = evals.build_report(3, results, 2, "DONE", "now")
    assert rep["totals"]["runs"] == 2 and rep["totals"]["pass_rate"] == 0.5
    assert rep["totals"]["avg_steps"] == 6 and rep["scenarios"][0]["passed"] == 1
    assert rep["scenarios"][0]["failures"][0]["assertion"] == "order_status:PLACED"


def test_report_files_roundtrip(monkeypatch, tmp_path):
    monkeypatch.setattr(evals, "REPORT_DIR", tmp_path)
    assert evals.latest_report() is None
    assert evals._next_eval_id() == 1
    evals._write(evals.build_report(1, [], 3, "RUNNING", "now", 39))
    assert evals.latest_report()["status"] == "RUNNING" and evals._next_eval_id() == 2


# ---------------------------------------------------------------- scheduler
def test_scheduler_off_by_default(monkeypatch):
    monkeypatch.setattr(scheduler, "settings", config.Settings())
    assert scheduler.start() is None


def test_scheduler_schedules_daily_job_at_morning_time(monkeypatch):
    import dataclasses
    monkeypatch.setattr(scheduler, "settings",
                        dataclasses.replace(config.Settings(), scheduler_enabled=True, morning_time="07:00"))
    try:
        assert scheduler.start() is not None
        nxt = scheduler.next_run_time()
        assert (nxt.hour, nxt.minute) == (7, 0) and str(nxt.tzinfo) in ("Asia/Kolkata", "Asia/Calcutta")
        assert scheduler.start() is scheduler._scheduler            # second start is a no-op
    finally:
        scheduler.stop()
    assert scheduler.next_run_time() is None


def test_scheduler_rejects_bad_time():
    with pytest.raises(ValueError):
        scheduler._parse_hhmm("7am")
    assert scheduler._parse_hhmm("06:30") == (6, 30)


# ---------------------------------------------------------------- propose_rule
def test_propose_rule_validation_and_never_activates(monkeypatch):
    ctx = ToolContext(run_id=1, root_run_id=1, agent="ops")
    assert not memory._propose_rule(ctx, "delete_everything", "x", "r")["ok"]
    assert not memory._propose_rule(ctx, "weekday_exclude_tag", "non_veg", "r")["ok"]          # needs weekday
    monkeypatch.setattr(memory, "_known_values", lambda: ({"spicy"}, {"paneer"}))
    bad = memory._propose_rule(ctx, "exclude_tag", "paneer", "r")                              # paneer is an item, not a tag
    assert not bad["ok"] and "unknown value" in bad["error"]
    from app.db import repo
    calls = []
    monkeypatch.setattr(repo, "create_rule_proposal", lambda *a, **k: calls.append(a) or 9, raising=False)
    res = memory._propose_rule(ctx, "exclude_ingredient", "paneer", "is hafte paneer mat lena")
    assert res == {"ok": True, "proposal_id": 9, "status": "PENDING"} and calls[0][3] == "paneer"
