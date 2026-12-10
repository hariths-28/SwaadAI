from dataclasses import replace
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import config
from app.api import webhook_routes
from app.contracts import OrderLine
from app.db import repo
from app.db.seed import reset_all
from app.integrations import pinelabs, whatsapp
from app.main import app


@pytest.fixture
def isolated_database(tmp_path, monkeypatch):
    from sqlmodel import create_engine
    from app import db as database_module

    engine = create_engine(
        f"sqlite:///{(tmp_path / 'swaad-integrations-test.db').as_posix()}",
        connect_args={"check_same_thread": False},
    )
    monkeypatch.setattr(database_module.session, "engine", engine)
    reset_all()
    yield
    engine.dispose()


def test_pinelabs_create_preauthorization_uses_documented_amount_and_headers(monkeypatch):
    now = datetime.now(timezone.utc)
    settings = replace(
        config.settings,
        pinelabs_client_id="client",
        pinelabs_client_secret="secret",
    )
    monkeypatch.setattr(pinelabs, "settings", settings)
    monkeypatch.setattr(pinelabs, "_TOKEN", None)
    monkeypatch.setattr(pinelabs, "_TOKEN_EXPIRES_AT", None)
    requests = []

    def fake_post(url, **kwargs):
        requests.append(("POST", url, kwargs))
        return httpx.Response(200, json={
            "access_token": "test-token",
            "expires_at": (now + timedelta(hours=1)).isoformat(),
        })

    def fake_request(method, url, **kwargs):
        requests.append((method, url, kwargs))
        return httpx.Response(200, json={
            "order_id": "pine-order-1",
            "redirect_url": "https://checkout.example/order-1",
        })

    monkeypatch.setattr(pinelabs.httpx, "post", fake_post)
    monkeypatch.setattr(pinelabs.httpx, "request", fake_request)

    result = pinelabs.create_preauthorization(2000, "hold-reference-1")

    assert result == {
        "order_id": "pine-order-1",
        "redirect_url": "https://checkout.example/order-1",
    }
    token_headers = requests[0][2]["headers"]
    assert token_headers["Request-ID"]
    assert token_headers["Request-Timestamp"].endswith("Z")
    checkout = requests[1][2]
    assert checkout["headers"]["Authorization"] == "Bearer test-token"
    assert checkout["json"]["order_amount"] == {"value": 200000, "currency": "INR"}
    assert checkout["json"]["pre_auth"] is True
    assert checkout["json"]["allowed_payment_methods"] == ["CARD"]


def test_pinelabs_amount_and_capture_validate_minor_units(monkeypatch):
    settings = replace(
        config.settings,
        pinelabs_client_id="client",
        pinelabs_client_secret="secret",
    )
    monkeypatch.setattr(pinelabs, "settings", settings)
    monkeypatch.setattr(pinelabs, "_TOKEN", "test-token")
    monkeypatch.setattr(
        pinelabs,
        "_TOKEN_EXPIRES_AT",
        datetime.now(timezone.utc) + timedelta(hours=1),
    )
    calls = []

    def fake_request(method, url, **kwargs):
        calls.append((method, url, kwargs))
        return httpx.Response(200, json={"data": {"status": "AUTHORIZED"}})

    monkeypatch.setattr(pinelabs.httpx, "request", fake_request)

    with pytest.raises(ValueError, match="two decimals"):
        pinelabs.capture("pine-order-1", 10.001, "capture-1")

    pinelabs.capture("pine-order-1", 12.34, "capture-1")
    assert calls[0][0:2] == (
        "PUT",
        "https://pluraluat.v2.pinepg.in/api/pay/v1/orders/pine-order-1/capture",
    )
    assert calls[0][2]["json"]["capture_amount"] == {"value": 1234, "currency": "INR"}


def test_whatsapp_buttons_and_signature_use_signed_request(monkeypatch):
    monkeypatch.setattr(
        whatsapp,
        "settings",
        replace(
            config.settings,
            whatsapp_token="token",
            whatsapp_phone_number_id="phone-id",
            whatsapp_graph_api_version="v21.0",
            family_whatsapp_number="+919876543210",
            whatsapp_app_secret="app-secret",
        ),
    )
    requests = []

    def fake_post(url, **kwargs):
        requests.append((url, kwargs))
        return httpx.Response(200, json={"messages": [{"id": "message-id"}]})

    monkeypatch.setattr(whatsapp.httpx, "post", fake_post)
    whatsapp.send_approval(7, "Please approve the weekly grocery order.")

    url, request = requests[0]
    assert url.endswith("/v21.0/phone-id/messages")
    assert request["json"]["to"] == "919876543210"
    assert [
        button["reply"]["id"]
        for button in request["json"]["interactive"]["action"]["buttons"]
    ] == ["approve:7", "reject:7"]

    body = b'{"test":true}'
    signature = "sha256=" + hmac.new(
        b"app-secret", body, hashlib.sha256
    ).hexdigest()
    assert whatsapp.verify_webhook_signature(body, signature)
    assert not whatsapp.verify_webhook_signature(body, "sha256=invalid")


def test_whatsapp_webhook_verifies_signature_and_uses_dashboard_reply_path(
    isolated_database, monkeypatch
):
    settings = replace(
        config.settings,
        whatsapp_verify_token="verify-token",
        whatsapp_app_secret="app-secret",
        family_whatsapp_number="+919876543210",
    )
    monkeypatch.setattr(webhook_routes, "settings", settings)
    monkeypatch.setattr(whatsapp, "settings", settings)
    from app.agent import ops_agent

    draft = repo.create_draft(
        [OrderLine(
            item_id="atta", sku="ATTA-5KG", name_en="Wheat flour",
            qty_packs=1, price_inr=260, priority="essential",
        )],
        [],
        run_id=42,
    )
    escalation_id = repo.create_escalation(
        "APPROVE_ORDER", "Please approve", 42, draft.draft_id,
    )
    replies = []
    monkeypatch.setattr(
        ops_agent,
        "on_family_reply",
        lambda escalation_id, approved, comment: replies.append(
            (escalation_id, approved, comment)
        ),
        raising=False,
    )
    payload = {
        "entry": [{
            "changes": [{
                "value": {
                    "messages": [{
                        "from": "919876543210",
                        "type": "interactive",
                        "interactive": {
                            "button_reply": {"id": f"approve:{escalation_id}"},
                        },
                    }],
                },
            }],
        }],
    }
    body = json.dumps(payload).encode()
    signature = "sha256=" + hmac.new(
        b"app-secret", body, hashlib.sha256
    ).hexdigest()

    with TestClient(app) as client:
        verified = client.get(
            "/webhooks/whatsapp",
            params={
                "hub.mode": "subscribe",
                "hub.verify_token": "verify-token",
                "hub.challenge": "challenge-value",
            },
        )
        denied = client.post("/webhooks/whatsapp", content=body)
        accepted = client.post(
            "/webhooks/whatsapp",
            content=body,
            headers={"X-Hub-Signature-256": signature},
        )

    assert verified.status_code == 200 and verified.text == "challenge-value"
    assert denied.status_code == 401
    assert accepted.status_code == 200
    assert accepted.json() == {"ok": True, "processed": 1, "ignored": 0}
    assert replies == [(escalation_id, True, None)]
    assert repo.get_order(draft.draft_id)["status"] == "APPROVED"


def test_pinelabs_webhook_confirms_provider_status_before_authorizing(
    isolated_database, monkeypatch
):
    settings = replace(config.settings, payments_mock=False)
    monkeypatch.setattr(webhook_routes, "settings", settings)
    hold_id = repo.create_payment_hold(
        "pine-order-1", 1000, "CREATED", "2026-12-14",
    )
    statuses = []
    monkeypatch.setattr(
        pinelabs,
        "get_order_status",
        lambda order_id: statuses.append(order_id) or "AUTHORIZED",
    )

    with TestClient(app) as client:
        response = client.post(
            "/webhooks/pinelabs",
            json={"event": "ORDER_AUTHORIZED", "data": {"order_id": "pine-order-1"}},
        )

    assert response.status_code == 200
    assert response.json() == {"ok": True, "updated": True, "status": "AUTHORIZED"}
    assert statuses == ["pine-order-1"]
    assert repo.get_hold()["status"] == "AUTHORIZED"
    assert repo.get_hold_by_provider_order_id("pine-order-1")["id"] == hold_id
