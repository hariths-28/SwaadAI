"""Provider webhooks (PRD Sections 9.4, 15.3, and 15.4)."""
from __future__ import annotations

import hmac
import json
import logging

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse

from app.config import settings
from app.db import repo
from app.integrations import pinelabs, whatsapp

router = APIRouter()
log = logging.getLogger(__name__)


@router.get("/webhooks/whatsapp")
def verify_whatsapp_webhook(
    mode: str | None = Query(default=None, alias="hub.mode"),
    token: str | None = Query(default=None, alias="hub.verify_token"),
    challenge: str | None = Query(default=None, alias="hub.challenge"),
) -> PlainTextResponse:
    if (
        mode != "subscribe"
        or not settings.whatsapp_verify_token
        or token is None
        or not hmac.compare_digest(token, settings.whatsapp_verify_token)
        or challenge is None
    ):
        raise HTTPException(status_code=403, detail="Webhook verification failed.")
    return PlainTextResponse(challenge)


def _whatsapp_messages(payload: dict) -> list[dict]:
    messages = []
    entries = payload.get("entry", [])
    if not isinstance(entries, list):
        return messages
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        for change in entry.get("changes", []):
            if not isinstance(change, dict):
                continue
            value = change.get("value", {})
            if not isinstance(value, dict):
                continue
            incoming = value.get("messages", [])
            if isinstance(incoming, list):
                messages.extend(item for item in incoming if isinstance(item, dict))
    return messages


def _approval_reply(message: dict) -> tuple[int, bool, str | None] | None:
    interactive = message.get("interactive", {})
    button_id = interactive.get("button_reply", {}).get("id")
    if not button_id:
        button_id = message.get("button", {}).get("payload")
    if not isinstance(button_id, str):
        return None
    action, separator, raw_id = button_id.partition(":")
    if not separator or action not in {"approve", "reject"} or not raw_id.isdigit():
        return None
    return int(raw_id), action == "approve", None


@router.post("/webhooks/whatsapp")
async def receive_whatsapp_webhook(request: Request) -> dict:
    raw_body = await request.body()
    try:
        valid_signature = whatsapp.verify_webhook_signature(
            raw_body,
            request.headers.get("X-Hub-Signature-256"),
        )
    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    if not valid_signature:
        raise HTTPException(status_code=401, detail="Invalid webhook signature.")
    try:
        payload = json.loads(raw_body)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=400, detail="Webhook body must be valid JSON.") from error
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Webhook body must be a JSON object.")

    authorized_sender = settings.family_whatsapp_number.strip().lstrip("+")
    if not authorized_sender.isdigit():
        raise HTTPException(status_code=503, detail="FAMILY_WHATSAPP_NUMBER is not configured.")
    processed = 0
    ignored = 0
    for message in _whatsapp_messages(payload):
        if message.get("from") != authorized_sender:
            ignored += 1
            continue
        reply = _approval_reply(message)
        if reply is None:
            ignored += 1
            continue
        from app.api.order_routes import EscalationReply, _reply_to_escalation
        from fastapi import HTTPException as FastAPIHTTPException

        escalation_id, approved, comment = reply
        try:
            _reply_to_escalation(
                escalation_id,
                approved,
                EscalationReply(comment=comment) if comment else None,
            )
        except FastAPIHTTPException as error:
            if error.status_code in {404, 409}:
                log.info("Ignoring duplicate or stale WhatsApp approval reply for %s", escalation_id)
                ignored += 1
                continue
            raise
        processed += 1
    return {"ok": True, "processed": processed, "ignored": ignored}


def _pine_order_id(payload: dict) -> str | None:
    for candidate in (
        payload.get("order_id"),
        (payload.get("data") or {}).get("order_id")
        if isinstance(payload.get("data"), dict) else None,
        (payload.get("order") or {}).get("order_id")
        if isinstance(payload.get("order"), dict) else None,
    ):
        if isinstance(candidate, str) and candidate:
            return candidate
    return None


@router.post("/webhooks/pinelabs")
async def receive_pinelabs_webhook(request: Request) -> dict:
    try:
        payload = await request.json()
    except ValueError as error:
        raise HTTPException(status_code=400, detail="Webhook body must be valid JSON.") from error
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Webhook body must be a JSON object.")
    provider_order_id = _pine_order_id(payload)
    if provider_order_id is None:
        raise HTTPException(status_code=422, detail="Webhook is missing order_id.")
    hold = repo.get_hold_by_provider_order_id(provider_order_id)
    if hold is None:
        return {"ok": True, "updated": False}
    if hold["status"] != "CREATED":
        return {"ok": True, "updated": False}
    try:
        provider_status = pinelabs.get_order_status(provider_order_id)
    except (ValueError, RuntimeError) as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    if provider_status == "AUTHORIZED":
        repo.set_payment_hold_status(hold["id"], "AUTHORIZED")
        return {"ok": True, "updated": True, "status": "AUTHORIZED"}
    if provider_status in {"FAILED", "CANCELLED"}:
        repo.set_payment_hold_status(hold["id"], provider_status)
        return {"ok": True, "updated": True, "status": provider_status}
    return {"ok": True, "updated": False}
