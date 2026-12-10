import json
from contextlib import contextmanager
from sqlalchemy import func, select
from app.agent.db import SessionLocal
from app.agent.models import AgentRun, TraceEvent


@contextmanager
def _session():
    s = SessionLocal()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def _row_dict(r) -> dict:
    return {c.name: getattr(r, c.name) for c in r.__table__.columns}


def create(**fields) -> int:
    with _session() as s:
        run = AgentRun(**fields)
        s.add(run)
        s.flush()
        return run.id


def load(run_id: int) -> dict:
    with _session() as s:
        run = s.get(AgentRun, run_id)
        if run is None:
            raise KeyError(f"agent_run {run_id} not found")
        return _row_dict(run)


def save(run_id: int, **fields) -> None:
    with _session() as s:
        run = s.get(AgentRun, run_id)
        for k, v in fields.items():
            setattr(run, k, v)


def running(run_id: int) -> None:
    save(run_id, status="RUNNING", wait_for=None)

def wait(run_id: int, wait_for: str, tool_call_id: str) -> None:
    save(run_id, status="WAITING", wait_for=wait_for, pending_tool_call_id=tool_call_id)

def done(run_id: int, result: dict | None = None) -> None:
    save(run_id, status="DONE", result=result or {}, summary=(result or {}).get("summary"))

def fail(run_id: int, error: str) -> None:
    save(run_id, status="FAILED", error=error)


def add_event(run_id: int, kind: str, name: str = "", data: dict | None = None,
              duration_ms: int | None = None) -> int:
    """Append a trace event; returns its id. seq is ordered across the whole root run."""
    clean = json.loads(json.dumps(data or {}, default=str, ensure_ascii=False))
    with _session() as s:
        run = s.get(AgentRun, run_id)
        root = run.root_run_id or run.id
        seq = (s.scalar(select(func.max(TraceEvent.seq)).where(TraceEvent.root_run_id == root)) or 0) + 1
        ev = TraceEvent(run_id=run_id, root_run_id=root, agent=run.agent, seq=seq, kind=kind,
                        name=name or "", data=clean, duration_ms=duration_ms)
        s.add(ev)
        s.flush()
        return ev.id


def find_waiting(agent: str, wait_for: str) -> int | None:
    with _session() as s:
        run = s.scalars(
            select(AgentRun)
            .where(AgentRun.agent == agent, AgentRun.status == "WAITING",
                   AgentRun.wait_for == wait_for)
            .order_by(AgentRun.id.desc())
        ).first()
        return run.id if run else None