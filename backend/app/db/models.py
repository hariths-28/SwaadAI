"""P4 domain tables from PRD Section 14.1."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlmodel import Field, SQLModel


class Household(SQLModel, table=True):
    __tablename__ = "household"

    id: int | None = Field(default=None, primary_key=True)
    name: str
    cook_name: str
    cook_phone: str
    cook_salutation: str = "didi"
    call_time: str = "07:00"
    pincode: str
    auto_limit_inr: float = 800
    weekly_budget_inr: float = 2000
    language: str = "hi"


class Member(SQLModel, table=True):
    __tablename__ = "member"

    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(index=True)
    name: str
    age: int
    likes: str = "[]"
    dislikes: str = "[]"


class Rule(SQLModel, table=True):
    __tablename__ = "rule"

    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(index=True)
    member_id: int | None = Field(default=None, index=True)
    type: str
    value: str
    weekday: int | None = None
    dates: str | None = None
    note: str = ""
    active: bool = True


class RuleProposal(SQLModel, table=True):
    __tablename__ = "rule_proposal"

    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(index=True)
    run_id: int
    member_name: str | None = None
    type: str
    value: str
    weekday: int | None = None
    reason: str
    status: str = "PENDING"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PantryItemRow(SQLModel, table=True):
    __tablename__ = "pantry_item"

    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(index=True)
    item_id: str = Field(index=True)
    qty: float
    unit: str
    daily_use: float
    confidence: float
    last_confirmed: str


class UsageEvent(SQLModel, table=True):
    __tablename__ = "usage_event"

    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(index=True)
    item_id: str = Field(index=True)
    date: str
    qty_before: float
    qty_after: float
    source: str


class DishHistory(SQLModel, table=True):
    __tablename__ = "dish_history"

    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(index=True)
    date: str = Field(index=True)
    main_id: str
    side_id: str
    staple_id: str


class Order(SQLModel, table=True):
    __tablename__ = "order"

    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(index=True)
    run_id: int
    status: str = "DRAFT"
    lines_json: str = "[]"
    skipped_json: str = "[]"
    total_inr: float = 0
    decision_reason: str = ""
    shop_order_id: str | None = None
    waybill: str | None = None
    shipment_status: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Escalation(SQLModel, table=True):
    __tablename__ = "escalation"

    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(index=True)
    run_id: int
    order_id: int | None = Field(default=None, index=True)
    kind: str
    message: str
    status: str = "OPEN"
    comment: str | None = None
    reminders_sent: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    resolved_at: datetime | None = None


class Notification(SQLModel, table=True):
    __tablename__ = "notification"

    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(index=True)
    run_id: int
    message: str
    kind: str = "info"
    channels: str = "[]"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PaymentHold(SQLModel, table=True):
    __tablename__ = "payment_hold"

    id: int | None = Field(default=None, primary_key=True)
    household_id: int = Field(index=True)
    pinelabs_order_id: str
    amount_inr: float
    spent_inr: float = 0
    status: str = "CREATED"
    week_start: str


class DemoFlags(SQLModel, table=True):
    __tablename__ = "demo_flags"

    id: int = Field(default=1, primary_key=True)
    pincode_ok: bool = True
    out_of_stock: str = "[]"
    rider_available: bool = True
    today: str | None = None
