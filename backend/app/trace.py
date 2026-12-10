"""Live trace of every thought, tool call, result and block (PRD 9.2, 11.5). Owner: P2.

P3 and P4 call this: trace.log(run_id, "call", "say", detail={"text": "..."}).
"""
from app.agent import store


def log(run_id: int, agent: str, kind: str, name: str | None = None,
        detail: dict | None = None, duration_ms: int | None = None) -> None:
    store.add_event(run_id, kind, name or "", detail, duration_ms=duration_ms)
