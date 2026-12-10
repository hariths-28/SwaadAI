"""Household read routes (PRD 9.4). Owner: P4."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.db import repo

router = APIRouter()


class PantryPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    qty: float | None = Field(default=None, ge=0)
    daily_use: float | None = Field(default=None, ge=0)


class HouseholdSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    name: str = Field(min_length=1, max_length=100)
    cook_name: str = Field(min_length=1, max_length=100)
    cook_phone: str = Field(min_length=1, max_length=32)
    cook_salutation: str = Field(min_length=1, max_length=40)
    call_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    pincode: str = Field(pattern=r"^\d{6}$")
    auto_limit_inr: float = Field(gt=0)
    weekly_budget_inr: float = Field(gt=0)
    language: str = Field(min_length=2, max_length=8)


class HouseholdMember(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int = Field(gt=0)
    household_id: int | None = None
    name: str = Field(min_length=1, max_length=100)
    age: int = Field(ge=0, le=120)
    likes: list[str] = Field(default_factory=list)
    dislikes: list[str] = Field(default_factory=list)


class HouseholdRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int | None = None
    household_id: int | None = None
    member_id: int | None = None
    type: Literal["exclude_tag", "exclude_ingredient", "weekday_exclude_tag"]
    value: str = Field(min_length=1, max_length=80)
    weekday: int | None = Field(default=None, ge=0, le=6)
    dates: list[str] | None = None
    note: str = Field(default="", max_length=200)
    active: bool = True


class SettingsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    household: HouseholdSettings
    members: list[HouseholdMember]
    rules: list[HouseholdRule]


@router.get("/api/households/{hid}/today")
def get_today(hid: int = 1) -> dict:
    try:
        from app.agent.db import SessionLocal, create_agent_tables
        from app.agent.models import AgentRun
        from app.call import call_agent
        from app.call import store as call_store
        from sqlalchemy import select

        repo.get_household(hid)
        order = repo.get_latest_order(hid)
        escalation = repo.get_latest_escalation(hid)
        hold = repo.get_hold(hid)
        notifications = repo.get_notifications(hid)
        create_agent_tables()
        with SessionLocal() as session:
            run_row = session.scalar(
                select(AgentRun)
                .where(AgentRun.household_id == hid, AgentRun.agent == "ops")
                .order_by(AgentRun.id.desc())
                .limit(1)
            )
            run = {
                "id": run_row.id,
                "agent": run_row.agent,
                "parent_run_id": run_row.parent_run_id,
                "status": run_row.status,
                "waiting_for": run_row.wait_for,
                "steps": run_row.step_count,
                "summary": run_row.summary,
                "started_at": run_row.created_at.isoformat(),
                "ended_at": (
                    run_row.updated_at.isoformat()
                    if run_row.status in {"DONE", "FAILED"} else None
                ),
                "llm_calls": run_row.llm_calls,
                "tokens": run_row.tokens,
            } if run_row else None
        latest_call = call_store.latest_call(hid)
        call = {
            "call_id": latest_call.id,
            "status": latest_call.status,
        } if latest_call else None
        chosen_menu = None
        if latest_call and latest_call.chosen_menu_index:
            menus = call_agent.menus_of(latest_call)
            chosen_menu = next(
                (menu.model_dump() for menu in menus
                 if menu.index == latest_call.chosen_menu_index),
                None,
            )
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error

    return {
        "run": run,
        "call": call,
        "chosen_menu": chosen_menu,
        "draft_or_order": ({
            "id": order["id"],
            "status": order["status"],
            "lines": order["lines"],
            "total_inr": order["total_inr"],
            "decision_reason": order["decision_reason"],
        } if order else None),
        "escalation": ({
            "id": escalation["id"],
            "kind": escalation["kind"],
            "message": escalation["message"],
            "status": escalation["status"],
        } if escalation else None),
        "notifications": [
            {
                "id": notification["id"],
                "message": notification["message"],
                "kind": notification["kind"],
                "created_at": notification["created_at"],
            }
            for notification in notifications
        ],
        "budget": ({
            "status": hold["status"],
            "amount_inr": hold["amount_inr"],
            "spent_inr": hold["spent_inr"],
            "remaining_inr": hold["remaining_inr"],
        } if hold else None),
        "summary": run["summary"] if run else None,
    }


@router.get("/api/households/{hid}/pantry")
def get_pantry(hid: int = 1) -> list[dict]:
    try:
        repo.get_household(hid)
        return [
            item.model_dump()
            for item in repo.get_pantry_current(hid=hid)
        ]
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.patch("/api/households/{hid}/pantry/{item_id}")
def patch_pantry(item_id: str, body: PantryPatch, hid: int = 1) -> dict:
    if not body.model_fields_set:
        raise HTTPException(status_code=422, detail="Provide qty or daily_use to update.")
    try:
        item = repo.update_pantry_item(
            item_id,
            qty=body.qty,
            daily_use=body.daily_use,
            hid=hid,
        )
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return item.model_dump()


@router.get("/api/households/{hid}/settings")
def get_settings(hid: int = 1) -> dict:
    try:
        return repo.get_settings(hid)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.put("/api/households/{hid}/settings")
def put_settings(body: SettingsRequest, hid: int = 1) -> dict:
    if body.household.id != hid:
        raise HTTPException(status_code=422, detail="Household id must match the path.")
    if len({member.id for member in body.members}) != len(body.members):
        raise HTTPException(status_code=422, detail="Member ids must be unique.")
    if any(member.household_id not in (None, hid) for member in body.members):
        raise HTTPException(status_code=422, detail="Member household ids must match the path.")
    if any(rule.household_id not in (None, hid) for rule in body.rules):
        raise HTTPException(status_code=422, detail="Rule household ids must match the path.")
    try:
        return repo.update_settings(
            hid,
            body.household.model_dump(exclude={"id"}),
            [member.model_dump() for member in body.members],
            [rule.model_dump() for rule in body.rules],
        )
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
