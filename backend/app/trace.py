"""Agent trace log: every step the agent takes and why. Owner: Person 3."""
from typing import Optional

from sqlmodel import Session, func, select

from app.db import engine
from app.models import TraceEvent


def log_trace(call_id: Optional[int], state: str, step: str, detail: str = "") -> TraceEvent:
    with Session(engine) as s:
        last = s.exec(select(func.max(TraceEvent.seq)).where(TraceEvent.call_id == call_id)).one()
        event = TraceEvent(call_id=call_id, seq=(last or 0) + 1, state=state, step=step, detail=detail)
        s.add(event)
        s.commit()
        s.refresh(event)
        return event
