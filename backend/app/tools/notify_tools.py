"""Approval and family notification tools for the Ops agent.

Owner: P4. Edit only if you are P4 (PRD Section 7.2).
"""
from __future__ import annotations

import logging
import threading

from app.brain.decide import decide
from app.contracts import GuardrailBlock, ToolContext, ToolSpec
from app.db import repo
from app.integrations import delhivery_mock

log = logging.getLogger(__name__)

APPROVAL_EXPIRY_SECONDS = 120
TIMERS_ENABLED = True


def _expire_approval(escalation_id: int) -> None:
    escalation = repo.get_escalation(escalation_id)
    if escalation is None or escalation["status"] != "OPEN":
        return
    try:
        resolved = repo.resolve_escalation(escalation_id, "EXPIRED", "no response")
    except ValueError:
        return
    from app.agent import ops_agent

    ops_agent.on_family_reply(resolved["id"], False, "no response")


def _schedule_expiry(escalation_id: int) -> None:
    if not TIMERS_ENABLED:
        return
    timer = threading.Timer(APPROVAL_EXPIRY_SECONDS, _expire_approval, args=(escalation_id,))
    timer.daemon = True
    timer.start()


def request_family_approval(ctx: ToolContext, draft_id: int, message: str) -> dict:
    if not message.strip() or len(message) > 400:
        raise ValueError("Approval message must contain 1–400 characters.")
    order = repo.get_order(draft_id)
    if order["household_id"] != ctx.household_id or order["run_id"] != ctx.root_run_id:
        raise GuardrailBlock(
            "DRAFT_ACCESS",
            "This approval request must refer to a draft created by the current Ops run.",
        )
    if order["status"] != "DRAFT":
        raise GuardrailBlock(
            "ORDER_STATE",
            f"Only a DRAFT order can be submitted for approval (current status: {order['status']}).",
        )
    if repo.get_open_escalation(ctx.household_id):
        raise GuardrailBlock(
            "APPROVAL_ALREADY_PENDING",
            "Resolve the household's existing approval request before creating another.",
        )

    draft = repo.get_draft(draft_id)
    household = repo.get_household(ctx.household_id)
    repo.advance_pantry(ctx.today, ctx.household_id)
    pantry = repo.get_pantry(ctx.household_id)
    hold = repo.get_hold(ctx.household_id)
    catalog = repo.get_catalog()
    serviceability = delhivery_mock.check_pincode(
        repo.get_household(ctx.household_id)["pincode"]
    )
    decision = decide(
        draft.lines,
        pantry,
        household,
        hold,
        serviceability["serviceable"],
        catalog,
    )
    if decision.reason_code not in {"OVER_LIMIT", "LOW_CONFIDENCE"}:
        raise GuardrailBlock(
            decision.reason_code,
            "Family approval is only for an over-limit or low-confidence draft; fix other blockers first.",
        )

    escalation_id = repo.create_escalation(
        kind="APPROVE_ORDER",
        message=message.strip(),
        run_id=ctx.root_run_id,
        order_id=draft_id,
        hid=ctx.household_id,
    )
    repo.set_order_status(
        draft_id,
        "PENDING_APPROVAL",
        decision_reason=decision.reason_code,
    )
    _schedule_expiry(escalation_id)
    channels = ["app"]
    whatsapp_error = None
    from app.config import settings

    if settings.whatsapp_enabled:
        from app.integrations import whatsapp

        try:
            whatsapp.send_approval(escalation_id, message.strip())
            channels.append("whatsapp")
        except (ValueError, RuntimeError) as error:
            whatsapp_error = str(error)
            log.warning("WhatsApp approval %s failed: %s", escalation_id, error)
    result = {
        "ok": True,
        "escalation_id": escalation_id,
        "draft_id": draft_id,
        "status": "PENDING_APPROVAL",
        "total_inr": draft.total_inr,
        "waiting_for": "family",
        "channels": channels,
    }
    if whatsapp_error:
        result["whatsapp_error"] = whatsapp_error
    return result


def notify_family(ctx: ToolContext, message: str, kind: str) -> dict:
    message = message.strip()
    if not message or len(message) > 400:
        raise ValueError("Family notification must contain 1–400 characters.")
    if kind not in {"info", "warning"}:
        raise ValueError("kind must be 'info' or 'warning'")
    notification_id = repo.add_notification(
        message,
        kind,
        ctx.root_run_id,
        ctx.household_id,
        channels=["app"],
        max_per_run=3,
    )
    if notification_id is None:
        raise GuardrailBlock(
            "NOTIFY_LIMIT",
            "This run has already sent the maximum of three family notifications.",
        )
    channels = ["app"]
    whatsapp_error = None
    from app.config import settings

    if settings.whatsapp_enabled:
        from app.integrations import whatsapp

        try:
            whatsapp.send_text(message)
            channels.append("whatsapp")
        except (ValueError, RuntimeError) as error:
            whatsapp_error = str(error)
            log.warning("WhatsApp notification %s failed: %s", notification_id, error)
        repo.set_notification_channels(notification_id, channels)

    result = {
        "ok": True,
        "notification_id": notification_id,
        "channels": channels,
    }
    if whatsapp_error:
        result["whatsapp_error"] = whatsapp_error
    return result


_REQUEST_APPROVAL_PARAMS = {
    "type": "object",
    "properties": {
        "draft_id": {"type": "integer"},
        "message": {
            "type": "string",
            "minLength": 1,
            "maxLength": 400,
            "description": "Explain the items, total, and why family approval is needed.",
        },
    },
    "required": ["draft_id", "message"],
    "additionalProperties": False,
}
_NOTIFY_FAMILY_PARAMS = {
    "type": "object",
    "properties": {
        "message": {"type": "string", "minLength": 1, "maxLength": 400},
        "kind": {"type": "string", "enum": ["info", "warning"]},
    },
    "required": ["message", "kind"],
    "additionalProperties": False,
}

TOOLS: list[ToolSpec] = [
    ToolSpec(
        name="request_family_approval",
        description="Pause this Ops run and ask the family to approve the exact draft when its only blocker is OVER_LIMIT or LOW_CONFIDENCE. The request expires after two minutes in demo mode. Cannot override out-of-stock, pincode, missing/unauthorized hold, or weekly-budget failures.",
        parameters=_REQUEST_APPROVAL_PARAMS,
        fn=request_family_approval,
        kind="wait",
        agents=("ops",),
        owner="P4",
        wait_for="family",
    ),
    ToolSpec(
        name="notify_family",
        description="Send a short informational or warning notification to the family app; when WhatsApp is enabled, also attempts WhatsApp delivery. Limited to three notifications per Ops run.",
        parameters=_NOTIFY_FAMILY_PARAMS,
        fn=notify_family,
        kind="act",
        agents=("ops",),
        owner="P4",
    ),
]
