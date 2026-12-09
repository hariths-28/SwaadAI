"""Escalation and payment-hold routes (PRD 9.4). Owner: P4."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field
from fastapi import APIRouter, HTTPException

from app.db import repo

router = APIRouter()


class EscalationReply(BaseModel):
    model_config = ConfigDict(extra="forbid")

    comment: str | None = Field(default=None, max_length=400)


def _reply_to_escalation(
    escalation_id: int,
    approved: bool,
    body: EscalationReply | None,
) -> dict:
    escalation = repo.get_escalation(escalation_id)
    if escalation is None:
        raise HTTPException(status_code=404, detail="Escalation not found.")
    if escalation["kind"] != "APPROVE_ORDER":
        raise HTTPException(status_code=409, detail="This escalation is not an order approval.")
    if escalation["status"] != "OPEN":
        raise HTTPException(status_code=409, detail="This escalation has already been resolved.")

    from app.agent import ops_agent

    on_family_reply = getattr(ops_agent, "on_family_reply", None)
    if not callable(on_family_reply):
        raise HTTPException(
            status_code=503,
            detail="The Ops agent approval-resume handler is not available yet.",
        )

    comment = body.comment if body else None
    status = "APPROVED" if approved else "REJECTED"
    try:
        repo.resolve_escalation(escalation_id, status, comment)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error

    on_family_reply(escalation_id, approved, comment)
    return {"ok": True}


@router.post("/api/escalations/{escalation_id}/approve")
def approve_escalation(
    escalation_id: int, body: EscalationReply | None = None
) -> dict:
    return _reply_to_escalation(escalation_id, True, body)


@router.post("/api/escalations/{escalation_id}/reject")
def reject_escalation(
    escalation_id: int, body: EscalationReply | None = None
) -> dict:
    return _reply_to_escalation(escalation_id, False, body)


@router.get("/api/payments/hold")
def get_payment_hold() -> dict:
    hold = repo.get_hold()
    if hold is None:
        return {
            "status": None,
            "amount_inr": 0,
            "spent_inr": 0,
            "remaining_inr": 0,
        }
    return {
        "status": hold["status"],
        "amount_inr": hold["amount_inr"],
        "spent_inr": hold["spent_inr"],
        "remaining_inr": hold["remaining_inr"],
    }
