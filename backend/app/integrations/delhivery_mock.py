"""Deterministic mock pincode and shipment adapter (PRD 15.5)."""
from __future__ import annotations

from app.config import settings
from app.db import repo

_SERVICEABLE_PINCODES = {"632014", "632006", "600001"}


def check_pincode(pincode: str) -> dict:
    if not pincode.isdigit() or len(pincode) != 6:
        raise ValueError("pincode must contain exactly six digits")
    flags = repo.get_demo_flags()
    return {
        "pincode": pincode,
        "serviceable": flags["pincode_ok"] and pincode in _SERVICEABLE_PINCODES,
    }


def create_shipment(order_id: int) -> dict:
    if order_id <= 0:
        raise ValueError("order_id must be a positive integer")
    flags = repo.get_demo_flags()
    rider_available = flags["rider_available"] and not settings.mock_no_rider
    result = {
        "waybill": f"DL{order_id}",
        "status": "ASSIGNED" if rider_available else "UNASSIGNED",
    }
    return result
