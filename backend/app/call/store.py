"""Small DB helpers for the call and call_turn tables, plus a trace helper that never breaks a call.

Every function opens its own session, so it is safe from the request thread and from P2's
background agent threads (PRD 16.2: "open a new session per thread").

Owner: P3. Edit only if you are P3 (PRD Section 7.2)."""
from __future__ import annotations

import logging
from contextlib import contextmanager

from sqlmodel import Session, func, select

from app import trace
from app.call.models import Call, CallTurn, now_iso
from app.db import session as db_session  # P4: engine lives here

log = logging.getLogger(__name__)


class CallNotFound(LookupError):
    pass


class CallStateError(RuntimeError):
    """The call is not in a state that allows this action (e.g. answering an ended call)."""


@contextmanager
def session():
    with Session(db_session.engine, expire_on_commit=False) as s:
        yield s


def create_call(**fields) -> Call:
    with session() as s:
        call = Call(**fields)
        s.add(call)
        s.commit()
        s.refresh(call)
        return call


def get_call(call_id: int) -> Call:
    with session() as s:
        call = s.get(Call, call_id)
        if call is None:
            raise CallNotFound(f"call {call_id} not found")
        return call


def update_call(call_id: int, **fields) -> Call:
    with session() as s:
        call = s.get(Call, call_id)
        if call is None:
            raise CallNotFound(f"call {call_id} not found")
        for key, value in fields.items():
            setattr(call, key, value)
        s.add(call)
        s.commit()
        s.refresh(call)
        return call


def latest_call(household_id: int = 1) -> Call | None:
    with session() as s:
        return s.exec(select(Call).where(Call.household_id == household_id)
                      .order_by(Call.id.desc()).limit(1)).first()


def count_calls_on(date: str, household_id: int = 1) -> int:
    with session() as s:
        return s.exec(select(func.count()).select_from(Call)
                      .where(Call.household_id == household_id, Call.date == date)).one()


def add_turn(call_id: int, speaker: str, text: str, audio_url: str | None = None) -> CallTurn:
    with session() as s:
        last = s.exec(select(func.max(CallTurn.seq)).where(CallTurn.call_id == call_id)).one()
        turn = CallTurn(call_id=call_id, seq=(last or 0) + 1, speaker=speaker, text=text, audio_url=audio_url)
        s.add(turn)
        s.commit()
        s.refresh(turn)
        return turn


def get_turns(call_id: int) -> list[CallTurn]:
    with session() as s:
        return list(s.exec(select(CallTurn).where(CallTurn.call_id == call_id).order_by(CallTurn.seq)).all())


def count_turns(call_id: int, speaker: str) -> int:
    with session() as s:
        return s.exec(select(func.count()).select_from(CallTurn)
                      .where(CallTurn.call_id == call_id, CallTurn.speaker == speaker)).one()


def trace_log(run_id: int | None, agent: str, kind: str, name: str | None = None,
              detail: dict | None = None, duration_ms: int | None = None) -> None:
    """P2's trace.log, but a trace problem must never break a live call."""
    if run_id is None:
        return
    try:
        trace.log(run_id, agent, kind, name, detail, duration_ms)
    except Exception as e:
        log.warning("trace.log failed (%s): %s %s %s", e, agent, kind, name)


__all__ = ["CallNotFound", "CallStateError", "now_iso", "create_call", "get_call", "update_call",
           "latest_call", "count_calls_on", "add_turn", "get_turns", "count_turns", "trace_log"]
