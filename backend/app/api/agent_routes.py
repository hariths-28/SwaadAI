"""Agent routes (PRD 9.4). Owner: P2. This router has no prefix; paths are full."""
import json
import time

from fastapi import APIRouter, Body, HTTPException
from sqlalchemy import select

from app import llm
from app.agent import evals, ops_agent, store
from app.agent.db import SessionLocal, create_agent_tables, reset_agent_tables
from app.agent.models import AgentRun, TraceEvent
from app.config import SCENARIOS_DIR

router = APIRouter()

_PING = {"type": "function", "function": {"name": "ping", "description": "Call this tool to say hello.",
                                          "parameters": {"type": "object", "properties": {}}}}


def _run_view(r: AgentRun) -> dict:
    finished = r.status in ("DONE", "FAILED")
    return {"id": r.id, "agent": r.agent, "parent_run_id": r.parent_run_id, "status": r.status,
            "waiting_for": r.wait_for, "steps": r.step_count, "summary": r.summary,
            "started_at": r.created_at.isoformat() + "Z",
            "ended_at": (r.updated_at.isoformat() + "Z") if finished else None,
            "llm_calls": r.llm_calls, "tokens": r.tokens, "error": r.error}


def _event_view(e: TraceEvent) -> dict:
    return {"id": e.id, "run_id": e.run_id, "agent": e.agent, "kind": e.kind, "name": e.name or None,
            "detail": e.data or {}, "duration_ms": e.duration_ms, "created_at": e.ts.isoformat() + "Z"}


def _scenario(scenario_id: str | None) -> dict | None:
    if not scenario_id:
        return None
    path = SCENARIOS_DIR / f"{scenario_id}.json"
    if not path.exists():
        raise HTTPException(404, f"unknown scenario {scenario_id}")
    return json.loads(path.read_text(encoding="utf-8"))


@router.post("/api/demo/reset")
def demo_reset(body: dict | None = Body(None)):
    scenario = _scenario((body or {}).get("scenario_id"))
    try:                                           # P4's seed; skipped while it is still a stub
        from app.db import seed
        if hasattr(seed, "reset_all"):
            seed.reset_all(scenario)
    except ImportError:
        pass
    reset_agent_tables()                           # runs, trace events, eval results
    return {"ok": True}


@router.post("/api/demo/run-morning")
def run_morning(body: dict | None = Body(None)):
    create_agent_tables()
    sid = (body or {}).get("scenario_id")
    _scenario(sid)                                 # 404 early on a bad id
    return {"run_id": ops_agent.start_morning(sid)}


@router.get("/api/runs/latest")
def latest_run():
    with SessionLocal() as s:
        r = s.scalars(select(AgentRun).where(AgentRun.agent == "ops").order_by(AgentRun.id.desc())).first()
        return _run_view(r) if r else None


@router.get("/api/runs/{run_id}")
def get_run(run_id: int):
    with SessionLocal() as s:
        r = s.get(AgentRun, run_id)
        if r is None:
            raise HTTPException(404, "run not found")
        return _run_view(r)


@router.get("/api/trace")
def get_trace(root_run_id: int, after_id: int = 0):
    with SessionLocal() as s:
        rows = s.scalars(select(TraceEvent)
                         .where(TraceEvent.root_run_id == root_run_id, TraceEvent.id > after_id)
                         .order_by(TraceEvent.id).limit(200)).all()
        return [_event_view(e) for e in rows]


@router.get("/api/llm/health")
def llm_health():
    t0 = time.time()
    from app.config import settings
    if settings.llm_provider == "mock":
        return {"ok": True, "model": "mock", "latency_ms": 0}
    try:
        r = llm.chat_with_tools([{"role": "user", "content": "Call the ping tool."}], [_PING], model=llm.MODEL)
        ok = any(c.name == "ping" for c in r.tool_calls)
        out = {"ok": ok, "model": llm.MODEL, "latency_ms": int((time.time() - t0) * 1000)}
        if not ok:
            out["error"] = "model replied but did not call the tool (pick a model that supports tool calling)"
        return out
    except Exception as e:
        return {"ok": False, "model": llm.MODEL, "latency_ms": int((time.time() - t0) * 1000), "error": str(e)}


@router.post("/api/evals/run")
def evals_run(body: dict | None = Body(None)):
    body = body or {}
    try:
        return {"eval_id": evals.start_eval(body.get("scenario_ids"), body.get("repeats", 3))}
    except KeyError as e:
        raise HTTPException(404, str(e))
    except RuntimeError as e:
        raise HTTPException(409, str(e))


@router.get("/api/evals/latest")
def evals_latest():
    return evals.latest_report()


@router.get("/api/scenarios")
def scenarios():
    return evals.list_scenarios()
