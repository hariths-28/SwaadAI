from datetime import datetime, timezone
from sqlalchemy import Integer, String, Text, JSON, DateTime, Boolean
from sqlalchemy.orm import Mapped, mapped_column
from app.agent.db import Base


def _utcnow() -> datetime:
    """Naive UTC time, as datetime.utcnow() returned (that call is deprecated since Python 3.12)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class AgentRun(Base):
    __tablename__ = "agent_run"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    agent: Mapped[str] = mapped_column(String(10))               # "ops" | "call"
    household_id: Mapped[int] = mapped_column(Integer, default=1)
    parent_run_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    root_run_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    system_prompt: Mapped[str] = mapped_column(Text, default="")
    goal: Mapped[str] = mapped_column(Text, default="")
    ctx: Mapped[dict] = mapped_column(JSON, default=dict)         # ToolContext as dict
    messages: Mapped[list] = mapped_column(JSON, default=list)    # OpenAI-format history
    status: Mapped[str] = mapped_column(String(10), default="RUNNING")  # RUNNING|WAITING|DONE|FAILED
    wait_for: Mapped[str | None] = mapped_column(String(10), nullable=True)
    pending_tool_call_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    step_count: Mapped[int] = mapped_column(Integer, default=0)
    llm_calls: Mapped[int] = mapped_column(Integer, default=0)
    tokens: Mapped[int] = mapped_column(Integer, default=0)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    scenario_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, onupdate=_utcnow)


class TraceEvent(Base):
    __tablename__ = "trace_event"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(Integer, index=True)
    root_run_id: Mapped[int] = mapped_column(Integer, index=True)
    agent: Mapped[str] = mapped_column(String(10), default="ops")
    seq: Mapped[int] = mapped_column(Integer)                     # ordered within root run
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    kind: Mapped[str] = mapped_column(String(20))                 # TraceKind
    name: Mapped[str] = mapped_column(String(80), default="")     # tool name, if any
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    ts: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)


class EvalResult(Base):
    __tablename__ = "eval_result"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    eval_id: Mapped[int] = mapped_column(Integer, default=0, index=True)
    run_no: Mapped[int] = mapped_column(Integer, default=1)
    scenario: Mapped[str] = mapped_column(String(80))
    passed: Mapped[bool] = mapped_column(Boolean, default=False)
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)