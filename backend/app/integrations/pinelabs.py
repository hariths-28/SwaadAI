"""Pine Labs hosted pre-authorization and capture client (PRD 15.3)."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from urllib.parse import quote
from uuid import uuid4

import httpx

from app.config import settings

_TOKEN: str | None = None
_TOKEN_EXPIRES_AT: datetime | None = None
_TIMEOUT_SECONDS = 15


def _request_headers() -> dict[str, str]:
    return {
        "Request-ID": str(uuid4()),
        "Request-Timestamp": datetime.now(timezone.utc).isoformat(
            timespec="seconds"
        ).replace("+00:00", "Z"),
    }


def _base_url() -> str:
    value = settings.pinelabs_base_url.rstrip("/")
    if not value.startswith("https://"):
        raise ValueError("PINELABS_BASE_URL must use HTTPS")
    return value


def _get_token() -> str:
    global _TOKEN, _TOKEN_EXPIRES_AT
    now = datetime.now(timezone.utc)
    if _TOKEN and _TOKEN_EXPIRES_AT and _TOKEN_EXPIRES_AT > now:
        return _TOKEN
    if not settings.pinelabs_client_id or not settings.pinelabs_client_secret:
        raise RuntimeError("PINELABS_CLIENT_ID and PINELABS_CLIENT_SECRET are required")
    try:
        response = httpx.post(
            f"{_base_url()}/api/auth/v1/token",
            headers={
                **_request_headers(),
                "Content-Type": "application/json",
            },
            json={
                "client_id": settings.pinelabs_client_id,
                "client_secret": settings.pinelabs_client_secret,
                "grant_type": "client_credentials",
            },
            timeout=_TIMEOUT_SECONDS,
        )
    except httpx.HTTPError as error:
        raise RuntimeError("Pine Labs token request failed due to a network error") from error
    if response.status_code != 200:
        raise RuntimeError(f"Pine Labs token request failed with HTTP {response.status_code}")
    try:
        data = response.json()
        token = data["access_token"]
        expires_at = datetime.fromisoformat(data["expires_at"].replace("Z", "+00:00"))
    except (ValueError, KeyError, TypeError) as error:
        raise RuntimeError("Pine Labs returned an invalid token response") from error
    if not isinstance(token, str) or not token:
        raise RuntimeError("Pine Labs returned an empty access token")
    if expires_at.tzinfo is None:
        raise RuntimeError("Pine Labs returned a timezone-naive token expiry")
    _TOKEN = token
    _TOKEN_EXPIRES_AT = expires_at
    return token


def _api_request(method: str, path: str, payload: dict | None = None) -> dict:
    try:
        response = httpx.request(
            method,
            f"{_base_url()}{path}",
            headers={
                **_request_headers(),
                "Authorization": f"Bearer {_get_token()}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=_TIMEOUT_SECONDS,
        )
    except httpx.HTTPError as error:
        raise RuntimeError(f"Pine Labs {method} request failed due to a network error") from error
    if response.status_code not in {200, 201}:
        raise RuntimeError(f"Pine Labs {method} {path} failed with HTTP {response.status_code}")
    try:
        body = response.json()
    except ValueError as error:
        raise RuntimeError("Pine Labs returned a non-JSON response") from error
    if not isinstance(body, dict):
        raise RuntimeError("Pine Labs returned an invalid response")
    return body


def _minor_units(amount_inr: float) -> int:
    amount = Decimal(str(amount_inr))
    rounded = amount.quantize(Decimal("0.01"))
    if amount <= 0 or amount != rounded:
        raise ValueError("Payment amount must be positive and use no more than two decimals")
    return int(rounded * 100)


def create_preauthorization(amount_inr: float, merchant_reference: str) -> dict:
    if not merchant_reference or len(merchant_reference) > 50:
        raise ValueError("merchant_reference must contain 1–50 characters")
    amount_value = _minor_units(amount_inr)
    response = _api_request(
        "POST",
        "/api/checkout/v1/orders",
        {
            "merchant_order_reference": merchant_reference,
            "order_amount": {"value": amount_value, "currency": "INR"},
            "integration_mode": "REDIRECT",
            "pre_auth": True,
            "allowed_payment_methods": ["CARD"],
            "notes": "Swaad.ai weekly grocery budget hold",
        },
    )
    order_id = response.get("order_id")
    redirect_url = response.get("redirect_url")
    if not isinstance(order_id, str) or not order_id:
        raise RuntimeError("Pine Labs checkout response is missing order_id")
    if not isinstance(redirect_url, str) or not redirect_url.startswith("https://"):
        raise RuntimeError("Pine Labs checkout response is missing a secure redirect_url")
    return {"order_id": order_id, "redirect_url": redirect_url}


def get_order_status(order_id: str) -> str:
    if not order_id:
        raise ValueError("order_id is required")
    response = _api_request(
        "GET",
        f"/api/pay/v1/orders/{quote(order_id, safe='')}",
    )
    data = response.get("data")
    if not isinstance(data, dict) or not isinstance(data.get("status"), str):
        raise RuntimeError("Pine Labs order response is missing its status")
    return data["status"].upper()


def capture(order_id: str, amount_inr: float, reference: str) -> dict:
    if not reference or len(reference) > 50:
        raise ValueError("capture reference must contain 1–50 characters")
    amount_value = _minor_units(amount_inr)
    return _api_request(
        "PUT",
        f"/api/pay/v1/orders/{quote(order_id, safe='')}/capture",
        {
            "merchant_capture_reference": reference,
            "capture_amount": {"value": amount_value, "currency": "INR"},
        },
    )


def cancel_preauthorization(order_id: str) -> dict:
    if not order_id:
        raise ValueError("order_id is required")
    return _api_request(
        "PUT",
        f"/api/pay/v1/orders/{quote(order_id, safe='')}/cancel",
    )
