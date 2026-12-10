"""Tables call and call_turn (PRD 14.3).

P4's db/session.py imports this module before create_all(), so these tables live in the same
SQLite file as everything else. Run ids (root_run_id, call_run_id) point at P2's agent_run table;
they are plain integers, not foreign keys, so this module doesn't depend on agent/models.py loading first.

Owner: P3. Edit only if you are P3 (PRD Section 7.2)."""
from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


class Call(SQLModel, table=True):
    __tablename__ = "call"

    id: Optional[int] = Field(default=None, primary_key=True)
    household_id: int = 1
    root_run_id: Optional[int] = Field(default=None, index=True)   # the Ops run that started this call
    call_run_id: Optional[int] = None                              # the Call agent run (set on answer)
    date: str                                                      # ISO date
    # SCHEDULED (a retry that rings later) | RINGING | IN_PROGRESS | ENDED | MISSED
    status: str = "RINGING"
    attempt: int = 1                                               # 1, or 2 for the retry
    focus_items: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    note_for_cook: Optional[str] = None
    menus_json: Optional[list[dict]] = Field(default=None, sa_column=Column(JSON))
    chosen_menu_index: Optional[int] = None
    questions_asked: int = 0
    pick_attempts: int = 0
    stock_reports_json: list[dict] = Field(default_factory=list, sa_column=Column(JSON))
    notes_for_family: Optional[str] = None
    fallback: bool = False                                         # U6: the fixed script took over this call
    started_at: Optional[str] = None                               # when it started ringing (microseconds)
    ended_at: Optional[str] = None


class CallTurn(SQLModel, table=True):
    __tablename__ = "call_turn"

    id: Optional[int] = Field(default=None, primary_key=True)
    call_id: int = Field(foreign_key="call.id", index=True)
    seq: int
    speaker: str                                                   # agent | cook
    text: str = ""
    audio_url: Optional[str] = None
    created_at: str = Field(default_factory=now_iso)
