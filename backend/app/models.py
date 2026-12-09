"""SQLModel tables (PRD Section 10.1). Owner: Person 3."""
from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class Household(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    cook_name: str
    cook_phone: str = ""
    cook_salutation: str = "didi"          # "didi" | "bhaiya"
    call_time: str = "07:00"
    pincode: str = ""
    auto_limit_inr: float = 800
    weekly_budget_inr: float = 2000
    language: str = "hi"


class Member(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id")
    name: str
    age: int
    likes: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    dislikes: list[str] = Field(default_factory=list, sa_column=Column(JSON))


class Rule(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id")
    member_id: Optional[int] = None        # None = whole family
    type: str                              # exclude_tag | exclude_ingredient | weekday_exclude_tag | fasting_dates
    value: str = ""
    weekday: Optional[int] = None          # 0 = Monday … 6 = Sunday
    dates: Optional[list[str]] = Field(default=None, sa_column=Column(JSON))
    note: str = ""


class PantryItemRow(SQLModel, table=True):
    __tablename__ = "pantry_item"
    id: Optional[int] = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id")
    item_id: str
    qty: float
    unit: str
    daily_use: float
    confidence: float
    last_confirmed: str                    # ISO date


class UsageEvent(SQLModel, table=True):
    __tablename__ = "usage_event"
    id: Optional[int] = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id")
    item_id: str
    date: str
    qty_before: float
    qty_after: float
    source: str                            # cook | delivery | decay | manual


class DishHistory(SQLModel, table=True):
    __tablename__ = "dish_history"
    id: Optional[int] = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id")
    date: str
    menu_index: int
    main_id: str
    side_id: str
    staple_id: str


class Call(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id")
    date: str
    state: str = "S0"
    attempts: int = 0
    chosen_menu_index: Optional[int] = None
    menus_json: Optional[list[dict]] = Field(default=None, sa_column=Column(JSON))
    started_at: Optional[str] = None
    ended_at: Optional[str] = None


class CallTurn(SQLModel, table=True):
    __tablename__ = "call_turn"
    id: Optional[int] = Field(default=None, primary_key=True)
    call_id: int = Field(foreign_key="call.id")
    seq: int
    speaker: str                           # agent | cook
    text: str = ""
    audio_url: Optional[str] = None
    state: str = ""
    created_at: str = Field(default_factory=_now)


class Order(SQLModel, table=True):
    __tablename__ = "order"
    id: Optional[int] = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id")
    call_id: Optional[int] = Field(default=None, foreign_key="call.id")
    # PENDING_APPROVAL | APPROVED | REJECTED | PLACED | SHIPPED | DELIVERED | FAILED | EXPIRED
    status: str = "PENDING_APPROVAL"
    lines_json: list[dict] = Field(default_factory=list, sa_column=Column(JSON))
    total_inr: float = 0
    decision_reason: str = ""
    shop_order_id: Optional[str] = None
    waybill: Optional[str] = None
    created_at: str = Field(default_factory=_now)


class Escalation(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id")
    order_id: Optional[int] = Field(default=None, foreign_key="order.id")
    kind: str                              # APPROVE_ORDER | COOK_UNREACHABLE | PINCODE | PAYMENT | NO_RIDER
    message: str = ""
    status: str = "OPEN"                   # OPEN | APPROVED | REJECTED | EXPIRED
    reminders_sent: int = 0
    created_at: str = Field(default_factory=_now)


class PaymentHold(SQLModel, table=True):
    __tablename__ = "payment_hold"
    id: Optional[int] = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id")
    pinelabs_order_id: Optional[str] = None
    amount_inr: float
    spent_inr: float = 0
    status: str = "CREATED"                # CREATED | AUTHORIZED | CAPTURED | CANCELLED | FAILED
    week_start: str


class TraceEvent(SQLModel, table=True):
    __tablename__ = "trace_event"
    id: Optional[int] = Field(default=None, primary_key=True)
    call_id: Optional[int] = Field(default=None, foreign_key="call.id")
    seq: int
    time: str = Field(default_factory=_now)
    state: str = ""
    step: str
    detail: str = ""
