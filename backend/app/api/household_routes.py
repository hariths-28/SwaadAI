"""Household read routes (PRD 9.4). Owner: P4."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.db import repo

router = APIRouter()


@router.get("/api/households/{hid}/today")
def get_today(hid: int = 1) -> dict:
    try:
        repo.get_household(hid)
        order = repo.get_latest_order(hid)
        escalation = repo.get_latest_escalation(hid)
        hold = repo.get_hold(hid)
        notifications = repo.get_notifications(hid)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error

    return {
        "run": None,
        "call": None,
        "chosen_menu": None,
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
        "summary": None,
    }


@router.get("/api/households/{hid}/pantry")
def get_pantry(hid: int = 1) -> list[dict]:
    try:
        repo.get_household(hid)
        return [item.model_dump() for item in repo.get_pantry(hid)]
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
