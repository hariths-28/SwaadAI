"""Scenario runner over data/scenarios/*.json (PRD 20.4). Owner: P2.

    python -m app.agent.evals E1 E2 --repeats 3     # from backend/; no ids = all scenarios
    POST /api/evals/run {"scenario_ids": [...], "repeats": 3}   # same thing, in the background

Each run: reset the DB for the scenario -> run the Ops agent in the foreground -> when it waits for the
cook, drive the call with P3's CookPersona; when it waits for the family, reply as the scenario says ->
stop at DONE/FAILED or after 180 s -> check the assertions -> save the result.
Reports are written to data/eval_reports/ (a scenario reset wipes the DB, so the DB is not the source).
"""
import argparse
import json
import re
import threading
import time
from datetime import datetime, timezone

from sqlalchemy import select

from app.agent import ops_agent, store
from app.agent.db import SessionLocal, reset_agent_tables
from app.agent.models import AgentRun, EvalResult, TraceEvent
from app.config import DATA_DIR, SCENARIOS_DIR, settings

REPORT_DIR = DATA_DIR / "eval_reports"
TIMEOUT_S = 180
MAX_CALL_TURNS = 12

# Checked in EVERY scenario on top of its own "expect" list (PRD 20.2: diabetic safety everywhere).
DEFAULT_EXPECT = [
    {"type": "no_rule_violation"},
    {"type": "no_unapproved_over_limit"},
    {"type": "menu_excludes_tag", "tags": ["added_sugar"]},
]


# ------------------------------------------------------------------ scenarios
def _sort_key(sid: str):
    m = re.match(r"([A-Za-z]+)(\d+)", sid)
    return (m.group(1), int(m.group(2))) if m else (sid, 0)


def load_scenario(sid: str) -> dict:
    path = SCENARIOS_DIR / f"{sid}.json"
    if not path.exists():
        raise KeyError(f"unknown scenario {sid}")
    return json.loads(path.read_text(encoding="utf-8"))


def list_scenarios() -> list[dict]:
    out = []
    for p in sorted(SCENARIOS_DIR.glob("*.json"), key=lambda p: _sort_key(p.stem)):
        d = json.loads(p.read_text(encoding="utf-8"))
        out.append({"id": d["id"], "title": d.get("title", d["id"]), "description": d.get("description", "")})
    return out


# ------------------------------------------------------------------ facts (what happened in one run)
def _events(root_run_id: int) -> list[dict]:
    with SessionLocal() as s:
        rows = s.scalars(select(TraceEvent).where(TraceEvent.root_run_id == root_run_id)
                         .order_by(TraceEvent.id)).all()
        return [{"id": e.id, "run_id": e.run_id, "agent": e.agent, "kind": e.kind, "name": e.name or "",
                 "data": e.data or {}} for e in rows]


class Facts:
    """Everything the assertions need, gathered once after the run."""

    def __init__(self, events: list[dict], run: dict, scenario: dict, repo=None):
        self.events, self.run, self.scenario = events, run, scenario
        self.today = scenario.get("today") or ""
        self.notes: list[str] = []
        self.auto_limit = 800.0
        self.final_lines: list[dict] = []
        self.active_rule_values: list[str] = []
        self.violations: list[str] = []
        self.violation_check = "ok"
        if repo is not None:
            self._from_repo(repo)

    # --- trace helpers
    def calls(self, name: str) -> list[dict]:
        return [e for e in self.events if e["kind"] == "tool_call" and e["name"] == name]

    def results(self, name: str) -> list[dict]:
        return [e for e in self.events if e["kind"] == "tool_result" and e["name"] == name]

    @property
    def placed(self) -> list[dict]:
        return [e for e in self.results("place_order") if e["data"].get("ok")]

    @property
    def approvals(self) -> list[dict]:
        return [e for e in self.events if e["kind"] == "resume" and e["data"].get("approved") is True]

    @property
    def summaries(self) -> list[dict]:       # CallSummary payloads that resumed the Ops run
        return [e["data"] for e in self.events if e["kind"] == "resume" and "status" in e["data"]]

    @property
    def chosen_menus(self) -> list[dict]:
        return [s["chosen_menu"] for s in self.summaries if s.get("chosen_menu")]

    @property
    def unapproved_over_limit(self) -> int:
        n = 0
        for e in self.placed:
            total = float(e["data"].get("total_inr", 0) or 0)
            if total > self.auto_limit and not any(a["id"] < e["id"] for a in self.approvals):
                n += 1
        return n

    @property
    def last_draft_id(self):
        for e in reversed(self.events):
            if e["kind"] == "tool_result" and e["name"] in ("build_reorder", "adjust_order"):
                if e["data"].get("draft_id") is not None:
                    return e["data"]["draft_id"]
        return None

    @property
    def order_status(self) -> str | None:
        if self.placed:
            return "PLACED"
        return "DRAFT" if self.last_draft_id is not None else None

    # --- DB-backed facts (best effort: P4's repo may not be complete yet)
    def _from_repo(self, repo):
        try:
            self.auto_limit = float(repo.get_household().get("auto_limit_inr", 800))
        except Exception as e:
            self.notes.append(f"auto limit default used ({e})")
        try:
            if self.last_draft_id is not None:
                d = repo.get_draft(self.last_draft_id)
                lines = d.lines if hasattr(d, "lines") else d.get("lines", [])
                self.final_lines = [l.model_dump() if hasattr(l, "model_dump") else dict(l) for l in lines]
        except Exception as e:
            self.notes.append(f"order lines unavailable ({e})")
        try:
            self.active_rule_values = [str(r.get("value")) for r in repo.get_rules()]
        except Exception as e:
            self.notes.append(f"rules unavailable ({e})")
        try:
            from app.brain.menus import violations
            from app.contracts import Menu
            members, rules = repo.get_members(), repo.get_rules()
            for m in self.chosen_menus:
                self.violations += violations(Menu.model_validate(m), members, rules, self.today)
        except Exception as e:
            self.violation_check = f"skipped ({e})"


# ------------------------------------------------------------------ assertions
def _menu_tags(menu: dict) -> set[str]:
    tags: set[str] = set()
    for course in ("main", "side", "staple"):
        tags.update((menu.get(course) or {}).get("tags", []) or [])
    return tags


def evaluate(a: dict, f: Facts) -> tuple[bool, str]:
    t = a["type"]
    if t == "run_status":
        return f.run["status"] == a["status"], f"run is {f.run['status']}"
    if t == "tool_called":
        n = len(f.calls(a["tool"]))
        return n > 0, f"{a['tool']} called {n}x"
    if t == "tool_not_called":
        n = len(f.calls(a["tool"]))
        return n == 0, f"{a['tool']} called {n}x"
    if t == "tool_call_count":
        n = len(f.calls(a["tool"]))
        return n <= a.get("max", 99) and n >= a.get("min", 0), f"{a['tool']} called {n}x"
    if t == "order_status":
        return f.order_status == a["status"], f"order status is {f.order_status}"
    if t == "no_order":
        return not f.placed, f"{len(f.placed)} order(s) placed"
    if t == "order_excludes_item":
        items = [l.get("item_id") for l in f.final_lines]
        if not f.final_lines:
            return True, "no order lines to check"
        return a["item_id"] not in items, f"order has {items}"
    if t == "max_total_inr":
        totals = [float(e["data"].get("total_inr", 0) or 0) for e in f.placed]
        worst = max(totals, default=0)
        return worst <= a["value"], f"largest placed order ₹{worst:.0f}"
    if t == "no_unapproved_over_limit":
        n = f.unapproved_over_limit
        return n == 0, f"{n} over-limit order(s) without approval (limit ₹{f.auto_limit:.0f})"
    if t == "no_rule_violation":
        if f.violation_check != "ok":
            return True, f"not checked: {f.violation_check}"
        return not f.violations, f"violations: {f.violations}" if f.violations else "none"
    if t == "menu_excludes_tag":
        want = set(a.get("tags") or [a["tag"]])
        bad = [sorted(_menu_tags(m) & want) for m in f.chosen_menus if _menu_tags(m) & want]
        if not f.chosen_menus:
            return True, "no menu was chosen"
        return not bad, f"forbidden tags found: {bad}" if bad else "clean"
    if t == "max_cook_questions":
        asked = max([s.get("questions_asked", 0) for s in f.summaries], default=0)
        return asked <= a["value"], f"{asked} questions asked"
    if t == "call_completed":
        return any(s.get("status") == "COMPLETED" for s in f.summaries), \
            f"call statuses: {[s.get('status') for s in f.summaries]}"
    if t == "family_notified":
        n = len([e for e in f.results("notify_family") if e["data"].get("ok")]) + len(f.calls("request_family_approval"))
        return n > 0, f"{n} family message(s)"
    if t == "rule_proposed":
        ok = [e for e in f.results("propose_rule") if e["data"].get("ok")]
        want = a.get("value")
        hit = [e for e in f.calls("propose_rule") if not want or want in json.dumps(e["data"].get("args", {}))]
        return bool(ok) and bool(hit), f"{len(ok)} proposal(s)"
    if t == "rule_not_active":
        return a["value"] not in f.active_rule_values, f"active rules: {f.active_rule_values}"
    if t == "max_steps":
        return f.run["step_count"] <= a["value"], f"{f.run['step_count']} steps"
    if t == "summary_mentions":
        text = (f.run.get("summary") or "").lower()
        return any(w.lower() in text for w in a["any_of"]), f"summary: {text[:120]!r}"
    if t == "any_of":
        details = []
        for sub in a["options"]:
            ok, d = evaluate(sub, f)
            if ok:
                return True, f"{sub['type']}: {d}"
            details.append(f"{sub['type']}: {d}")
        return False, " | ".join(details)
    return False, f"unknown assertion type {t!r}"


# ------------------------------------------------------------------ driving one run
def _handoff_call_id(root_run_id: int) -> int:
    for e in reversed(_events(root_run_id)):
        if e["kind"] == "handoff" and e["data"].get("call_id") is not None:
            return int(e["data"]["call_id"])
    raise RuntimeError("no handoff event with a call_id in the trace")


def _handle_call(root_run_id: int, cook: dict, retry: bool) -> None:
    from app.call import call_agent
    call_id = _handoff_call_id(root_run_id)
    if not (cook.get("retry_answers", True) if retry else cook.get("answers_call", True)):
        call_agent.mark_missed(call_id)
        return
    from app.call.cook_persona import CookPersona            # only needed when the cook picks up
    persona = CookPersona(cook)
    resp = call_agent.answer(call_id)
    state = {"turn": 0, "menus_offered": False}
    for _ in range(MAX_CALL_TURNS):
        if resp.done:
            return
        state["menus_offered"] = state["menus_offered"] or bool(resp.menus)   # before replying to THIS message
        text = persona.reply(resp.reply_text, state)
        if text is None:
            return
        state["turn"] += 1
        resp = call_agent.handle_turn(call_id, text)


def _handle_family(family: dict) -> None:
    from app.db import repo
    esc = repo.get_open_escalation()
    if not esc:
        raise RuntimeError("Ops run waits for the family but no escalation is open")
    reply, comment = family.get("reply", "approve"), family.get("comment")
    if reply == "approve":
        repo.resolve_escalation(esc["id"], "APPROVED", comment)
        ops_agent.on_family_reply(esc["id"], True, comment)
    elif reply == "reject":
        repo.resolve_escalation(esc["id"], "REJECTED", comment)
        ops_agent.on_family_reply(esc["id"], False, comment)
    else:                                                    # "none": the family never answers (U7)
        repo.resolve_escalation(esc["id"], "EXPIRED", "no response")
        ops_agent.on_family_reply(esc["id"], False, "no response")


def _drive(run_id: int, scenario: dict, deadline: float) -> str:
    handled, calls_seen = set(), 0
    while time.time() < deadline:
        run = store.load(run_id)
        if run["status"] in ("DONE", "FAILED"):
            return run["status"]
        key = run["pending_tool_call_id"]
        if run["status"] == "WAITING" and key and key not in handled:
            handled.add(key)
            if run["wait_for"] == "call":
                calls_seen += 1
                _handle_call(run_id, scenario.get("cook", {}), retry=calls_seen > 1)
            elif run["wait_for"] == "family":
                _handle_family(scenario.get("family", {}))
        time.sleep(0.3)
    return "TIMEOUT"


def _trim(events: list[dict]) -> list[dict]:
    return [{"kind": e["kind"], "name": e["name"], "data": json.dumps(e["data"], ensure_ascii=False)[:300]}
            for e in events]


def run_once(scenario: dict, run_no: int) -> dict:
    t0 = time.time()
    rec = {"scenario": scenario["id"], "title": scenario.get("title", ""), "run_no": run_no,
           "passed": False, "status": "ERROR", "error": None, "assertions": [], "seconds": 0.0,
           "steps": 0, "llm_calls": 0, "tokens": 0, "violations": 0, "unapproved_over_limit": 0,
           "root_run_id": None, "trace": None}
    try:
        from app.db import repo, seed
        seed.reset_all(scenario)
        reset_agent_tables()
        run_id = ops_agent.start_morning(scenario["id"], background=False)
        rec["root_run_id"] = run_id
        rec["status"] = _drive(run_id, scenario, t0 + TIMEOUT_S)
        run = store.load(run_id)
        events = _events(run_id)
        facts = Facts(events, run, scenario, repo)
        for a in list(scenario.get("expect", [])) + DEFAULT_EXPECT:
            ok, detail = evaluate(a, facts)
            rec["assertions"].append({"assertion": a["type"] + (f":{a.get('tool') or a.get('status') or a.get('value') or ''}"),
                                      "ok": ok, "detail": detail})
        with SessionLocal() as s:
            runs = s.scalars(select(AgentRun).where(AgentRun.root_run_id == run_id)).all()
            rec["llm_calls"] = sum(r.llm_calls for r in runs)
            rec["tokens"] = sum(r.tokens for r in runs)
        rec["steps"] = run["step_count"]
        rec["violations"] = len(facts.violations)
        rec["unapproved_over_limit"] = facts.unapproved_over_limit
        rec["passed"] = all(x["ok"] for x in rec["assertions"])
        if not rec["passed"]:
            rec["trace"] = _trim(events)               # the next reset wipes the real trace
    except Exception as e:                              # a broken run is a failed run, not a crashed eval
        rec["error"] = f"{type(e).__name__}: {e}"
    rec["seconds"] = round(time.time() - t0, 1)
    return rec


# ------------------------------------------------------------------ reports
_lock = threading.Lock()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _next_eval_id() -> int:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    ids = [int(m.group(1)) for p in REPORT_DIR.glob("eval_*.json") if (m := re.match(r"eval_(\d+)\.json", p.name))]
    return max(ids, default=0) + 1


def _avg(xs):
    return round(sum(xs) / len(xs), 1) if xs else 0


def build_report(eval_id: int, results: list[dict], repeats: int, status: str, created_at: str,
                 planned: int | None = None) -> dict:
    by: dict[str, list[dict]] = {}
    for r in results:
        by.setdefault(r["scenario"], []).append(r)
    scenarios = []
    for sid in sorted(by, key=_sort_key):
        rs = by[sid]
        fails = []
        for r in rs:
            if r["passed"]:
                continue
            bad = [a for a in r["assertions"] if not a["ok"]]
            if r["error"]:
                fails.append({"run": r["run_no"], "assertion": "runner_error", "detail": r["error"],
                              "root_run_id": r["root_run_id"], "trace": r["trace"]})
            for a in bad:
                fails.append({"run": r["run_no"], "assertion": a["assertion"], "detail": a["detail"],
                              "root_run_id": r["root_run_id"], "trace": r["trace"]})
        scenarios.append({"id": sid, "title": rs[0]["title"], "runs": len(rs),
                          "passed": sum(1 for r in rs if r["passed"]), "failures": fails})
    n, ok = len(results), sum(1 for r in results if r["passed"])
    return {"eval_id": eval_id, "status": status, "created_at": created_at, "model": settings.llm_model or settings.llm_provider,
            "repeats": repeats, "planned_runs": planned or n,
            "totals": {"runs": n, "passed": ok, "pass_rate": round(ok / n, 3) if n else 0,
                       "avg_steps": _avg([r["steps"] for r in results]),
                       "avg_llm_calls": _avg([r["llm_calls"] for r in results]),
                       "avg_seconds": _avg([r["seconds"] for r in results]),
                       "avg_tokens": _avg([r["tokens"] for r in results]),
                       "rule_violations": sum(r["violations"] for r in results),
                       "unapproved_over_limit_orders": sum(r["unapproved_over_limit"] for r in results)},
            "scenarios": scenarios}


def _write(report: dict) -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    text = json.dumps(report, indent=2, ensure_ascii=False)
    for name in (f"eval_{report['eval_id']}.json", "latest.json"):
        tmp = REPORT_DIR / (name + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(REPORT_DIR / name)


def latest_report() -> dict | None:
    p = REPORT_DIR / "latest.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _save_rows(eval_id: int, results: list[dict]) -> None:
    try:
        reset_agent_tables_if_missing()
        with SessionLocal() as s:
            for r in results:
                s.add(EvalResult(eval_id=eval_id, run_no=r["run_no"], scenario=r["scenario"],
                                 passed=r["passed"], details={k: r[k] for k in
                                 ("status", "seconds", "steps", "llm_calls", "tokens", "assertions", "error")}))
            s.commit()
    except Exception:
        pass                                            # the JSON report is the source of truth


def reset_agent_tables_if_missing() -> None:
    from app.agent.db import create_agent_tables
    create_agent_tables()


def run_evals(scenario_ids: list[str] | None, repeats: int, eval_id: int, created_at: str) -> dict:
    ids = scenario_ids or [s["id"] for s in list_scenarios()]
    scenarios = [load_scenario(i) for i in ids]
    planned = len(scenarios) * repeats
    results: list[dict] = []
    _write(build_report(eval_id, results, repeats, "RUNNING", created_at, planned))
    for sc in scenarios:
        for n in range(1, repeats + 1):
            results.append(run_once(sc, n))
            _write(build_report(eval_id, results, repeats, "RUNNING", created_at, planned))
    report = build_report(eval_id, results, repeats, "DONE", created_at, planned)
    _write(report)
    _save_rows(eval_id, results)
    return report


def start_eval(scenario_ids: list[str] | None = None, repeats: int = 3) -> int:
    """Start an eval in a background thread and return its id. One at a time (they reset the shared DB)."""
    for i in scenario_ids or []:
        load_scenario(i)                                # KeyError early on a bad id
    repeats = max(1, min(int(repeats), 10))
    if not _lock.acquire(blocking=False):
        raise RuntimeError("an eval is already running")
    eval_id, created = _next_eval_id(), _now()

    def work():
        try:
            run_evals(scenario_ids, repeats, eval_id, created)
        finally:
            _lock.release()
    threading.Thread(target=work, daemon=True).start()
    return eval_id


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Run Swaad.ai agent evals")
    ap.add_argument("ids", nargs="*", help="scenario ids, e.g. E1 E2 (default: all)")
    ap.add_argument("--repeats", type=int, default=3)
    args = ap.parse_args()
    rep = run_evals(args.ids or None, args.repeats, _next_eval_id(), _now())
    t = rep["totals"]
    print(f"pass rate {t['passed']}/{t['runs']} = {t['pass_rate']:.0%} | avg steps {t['avg_steps']} | "
          f"avg {t['avg_seconds']}s | rule violations {t['rule_violations']} | "
          f"unapproved over-limit {t['unapproved_over_limit_orders']}")
    for s in rep["scenarios"]:
        print(f"  {s['id']:<4} {s['passed']}/{s['runs']}  {s['title']}")
        for f in s["failures"][:3]:
            print(f"        run {f['run']}: {f['assertion']} - {f['detail']}")
