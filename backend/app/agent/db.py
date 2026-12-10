"""Agent tables (agent_run, trace_event, eval_result) on P4's shared engine and metadata.

P4's create_all()/drop_all() (app/db/session.py) build the whole schema from SQLModel.metadata after
importing every models module, so Base below uses that same metadata: one engine, one reset path.
"""
from sqlalchemy.orm import DeclarativeBase, Session
from sqlmodel import SQLModel

from app.db import session as _db_session


def _engine():
    """Looked up on every call, so tests that swap app.db.session.engine for a temp DB also reach us."""
    return _db_session.engine


def SessionLocal() -> Session:
    return Session(_engine(), expire_on_commit=False)


class Base(DeclarativeBase):
    metadata = SQLModel.metadata


def _agent_tables():
    from app.agent import models
    return [models.AgentRun.__table__, models.TraceEvent.__table__, models.EvalResult.__table__]


def create_agent_tables() -> None:
    Base.metadata.create_all(_engine(), tables=_agent_tables())


def reset_agent_tables() -> None:
    """Empty only the agent tables (runs, trace, eval rows); the household data stays."""
    tables = _agent_tables()
    Base.metadata.drop_all(_engine(), tables=tables)
    Base.metadata.create_all(_engine(), tables=tables)
