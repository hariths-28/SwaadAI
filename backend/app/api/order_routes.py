"""Escalation and payment-hold routes (PRD 9.4). Owner: P4."""
from __future__ import annotations

from datetime import date, timedelta
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field
from fastapi import APIRouter, HTTPException, Query

from app.config import settings
from app.db import repo
from app.integrations import pinelabs

router = APIRouter()


class EscalationReply(BaseModel):
    model_config = ConfigDict(extra="forbid")

    comment: str | None = Field(default=None, max_length=400)


class PaymentHoldRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount_inr: float = Field(gt=0, le=100000)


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


@router.get("/api/households/{hid}/orders")
def get_orders(
    hid: int = 1,
    limit: int = Query(default=100, ge=1, le=500),
) -> list[dict]:
    try:
        repo.get_household(hid)
        return [
            {
                key: order[key]
                for key in (
                    "id", "status", "lines", "total_inr", "decision_reason",
                    "shop_order_id", "waybill", "created_at",
                )
            }
            for order in repo.get_orders(hid, limit)
        ]
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.post("/api/orders/{order_id}/deliver")
def mark_order_delivered(order_id: int) -> dict:
    try:
        repo.record_delivery(order_id)
        order = repo.get_order(order_id)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {
        key: order[key]
        for key in (
            "id", "status", "lines", "total_inr", "decision_reason",
            "shop_order_id", "waybill", "created_at",
        )
    }


@router.get("/api/households/{hid}/rule-proposals")
def get_rule_proposals(hid: int = 1) -> list[dict]:
    try:
        repo.get_household(hid)
        return [
            {
                key: proposal[key]
                for key in (
                    "id", "member_name", "type", "value", "weekday",
                    "reason", "status",
                )
            }
            for proposal in repo.get_rule_proposals(hid)
        ]
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


def _resolve_rule_proposal(proposal_id: int, accepted: bool) -> dict:
    proposals = repo.get_rule_proposals()
    proposal = next((item for item in proposals if item["id"] == proposal_id), None)
    if proposal is None:
        raise HTTPException(status_code=404, detail="Rule proposal not found.")
    if accepted:
        if proposal["type"] == "exclude_ingredient":
            valid = proposal["value"] in repo.get_items_meta()
        else:
            tags = {
                tag
                for dish in repo.get_dishes()
                for tag in dish.tags
            }
            valid = proposal["value"] in tags
        if not valid:
            raise HTTPException(status_code=422, detail="Proposal contains an unknown rule value.")
        if (
            proposal["type"] == "weekday_exclude_tag"
            and proposal["weekday"] not in range(7)
        ):
            raise HTTPException(status_code=422, detail="Proposal has an invalid weekday.")
    try:
        return repo.resolve_rule_proposal(proposal_id, accepted)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/api/rule-proposals/{proposal_id}/accept")
def accept_rule_proposal(proposal_id: int) -> dict:
    proposal = _resolve_rule_proposal(proposal_id, True)
    return {
        key: proposal[key]
        for key in ("id", "member_name", "type", "value", "weekday", "reason", "status")
    }


@router.post("/api/rule-proposals/{proposal_id}/reject")
def reject_rule_proposal(proposal_id: int) -> dict:
    proposal = _resolve_rule_proposal(proposal_id, False)
    return {
        key: proposal[key]
        for key in ("id", "member_name", "type", "value", "weekday", "reason", "status")
    }


@router.post("/api/payments/hold")
def create_payment_hold(body: PaymentHoldRequest) -> dict:
    flags = repo.get_demo_flags()
    today = date.fromisoformat(flags["today"]) if flags["today"] else date.today()
    week_start = (today - timedelta(days=today.weekday())).isoformat()
    current = repo.get_latest_hold_record()
    if current and current["status"] in {"CREATED", "AUTHORIZED"}:
        raise HTTPException(status_code=409, detail="An active weekly payment hold already exists.")

    provider_order_id = f"mock-{uuid4().hex}"
    checkout_url = "mock://authorized"
    status = "AUTHORIZED"
    if not settings.payments_mock:
        try:
            payment = pinelabs.create_preauthorization(body.amount_inr, provider_order_id)
        except (ValueError, RuntimeError) as error:
            raise HTTPException(status_code=503, detail=str(error)) from error
        provider_order_id = payment["order_id"]
        checkout_url = payment["redirect_url"]
        status = "CREATED"
    try:
        hold_id = repo.create_payment_hold(
            provider_order_id, body.amount_inr, status, week_start
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return {"checkout_url": checkout_url, "hold_id": hold_id, "status": status}


@router.post("/api/payments/close-week")
def close_payment_week() -> dict:
    hold = repo.get_latest_hold_record()
    if hold is None:
        raise HTTPException(status_code=404, detail="No payment hold exists.")
    if hold["status"] != "AUTHORIZED":
        raise HTTPException(
            status_code=409,
            detail=f"Cannot close a hold in status {hold['status']}.",
        )
    captured = hold["spent_inr"]
    released = max(0, hold["amount_inr"] - captured)
    if not settings.payments_mock:
        try:
            if captured > 0:
                pinelabs.capture(
                    hold["pinelabs_order_id"],
                    captured,
                    f"capture-{hold['id']}",
                )
            else:
                pinelabs.cancel_preauthorization(hold["pinelabs_order_id"])
        except (ValueError, RuntimeError) as error:
            raise HTTPException(status_code=502, detail=str(error)) from error
    try:
        repo.set_payment_hold_status(
            hold["id"],
            "CAPTURED" if captured > 0 or settings.payments_mock else "CANCELLED",
        )
    except (LookupError, ValueError) as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {"captured_inr": captured, "released_inr": released}
