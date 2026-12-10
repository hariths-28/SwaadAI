"""WhatsApp Cloud API sender and signed webhook verification (PRD 15.4)."""
from __future__ import annotations

import hashlib
import hmac

import httpx

from app.config import settings


def _phone_number(recipient: str | None = None) -> str:
    value = (recipient or settings.family_whatsapp_number).strip().lstrip("+")
    if not value.isdigit():
        raise RuntimeError("FAMILY_WHATSAPP_NUMBER must be configured as an E.164 number")
    return value


def _endpoint() -> str:
    version = settings.whatsapp_graph_api_version.strip()
    if not version or not version.startswith("v"):
        raise RuntimeError("WHATSAPP_GRAPH_API_VERSION must be configured")
    if not settings.whatsapp_phone_number_id:
        raise RuntimeError("WHATSAPP_PHONE_NUMBER_ID must be configured")
    if not settings.whatsapp_token:
        raise RuntimeError("WHATSAPP_TOKEN must be configured")
    return (
        f"https://graph.facebook.com/{version}/"
        f"{settings.whatsapp_phone_number_id}/messages"
    )


def _send(payload: dict) -> dict:
    response = httpx.post(
        _endpoint(),
        headers={"Authorization": f"Bearer {settings.whatsapp_token}"},
        json=payload,
        timeout=10,
    )
    if response.status_code not in {200, 201}:
        raise RuntimeError(f"WhatsApp send failed with HTTP {response.status_code}")
    try:
        body = response.json()
    except ValueError as error:
        raise RuntimeError("WhatsApp returned a non-JSON response") from error
    if not isinstance(body, dict):
        raise RuntimeError("WhatsApp returned an invalid response")
    return body


def send_text(message: str, recipient: str | None = None) -> dict:
    if not message.strip() or len(message) > 4000:
        raise ValueError("WhatsApp text must contain 1–4000 characters")
    return _send({
        "messaging_product": "whatsapp",
        "to": _phone_number(recipient),
        "type": "text",
        "text": {"body": message},
    })


def send_approval(
    escalation_id: int, message: str, recipient: str | None = None
) -> dict:
    if escalation_id <= 0:
        raise ValueError("escalation_id must be positive")
    if not message.strip() or len(message) > 1024:
        raise ValueError("Approval message must contain 1–1024 characters")
    return _send({
        "messaging_product": "whatsapp",
        "to": _phone_number(recipient),
        "type": "interactive",
        "interactive": {
            "type": "button",
            "body": {"text": message},
            "action": {
                "buttons": [
                    {
                        "type": "reply",
                        "reply": {
                            "id": f"approve:{escalation_id}",
                            "title": "Approve",
                        },
                    },
                    {
                        "type": "reply",
                        "reply": {
                            "id": f"reject:{escalation_id}",
                            "title": "Reject",
                        },
                    },
                ],
            },
        },
    })


def verify_webhook_signature(payload: bytes, signature: str | None) -> bool:
    secret = settings.whatsapp_app_secret
    if not secret:
        raise RuntimeError("WHATSAPP_APP_SECRET must be configured for webhook verification")
    if not signature or not signature.startswith("sha256="):
        return False
    expected = hmac.new(
        secret.encode("utf-8"),
        payload,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(signature.removeprefix("sha256="), expected)
