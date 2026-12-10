"""Reset and seed the demo database. Owner: P4 (PRD Section 16.4)."""
from __future__ import annotations

import json
from copy import deepcopy
from datetime import date, timedelta

from app.config import DATA_DIR
from app.db.models import (
    DemoFlags, Household, Member, PantryItemRow, PaymentHold, Rule,
)
from app.db.session import create_all, drop_all, get_session


def _read_json(filename: str) -> dict | list:
    with (DATA_DIR / filename).open(encoding="utf-8") as file:
        return json.load(file)


def _week_start(today: str) -> str:
    current = date.fromisoformat(today)
    return (current - timedelta(days=current.weekday())).isoformat()


def reset_all(scenario: dict | None = None) -> None:
    """Recreate all known tables and seed the default household plus overrides."""
    scenario = deepcopy(scenario or {})
    drop_all()
    create_all()

    household_data = _read_json("default_household.json")
    items = {entry["item_id"]: entry for entry in _read_json("items.json")}
    pantry_data = {entry["item_id"]: entry for entry in _read_json("default_pantry.json")}

    for item_id, values in scenario.get("pantry_overrides", {}).items():
        if item_id not in pantry_data:
            raise ValueError(f"Scenario overrides unknown pantry item: {item_id}")
        pantry_data[item_id].update(values)

    household_values = dict(household_data["household"])
    household_values.update(scenario.get("household_overrides", {}))
    today = scenario.get("today") or date.today().isoformat()
    flags = {
        "pincode_ok": True,
        "out_of_stock": [],
        "rider_available": True,
        "today": today,
    }
    flags.update(scenario.get("flags", {}))
    if "today" in scenario:
        flags["today"] = scenario["today"]

    hold_values = {
        "status": "AUTHORIZED",
        "amount_inr": 2000,
        "spent_inr": 0,
    }
    hold_values.update(scenario.get("hold") or {})

    with get_session() as session:
        session.add(Household(**household_values))
        for member in household_data["members"]:
            session.add(Member(
                id=member["id"],
                household_id=household_values["id"],
                name=member["name"],
                age=member["age"],
                likes=json.dumps(member.get("likes", []), ensure_ascii=False),
                dislikes=json.dumps(member.get("dislikes", []), ensure_ascii=False),
            ))
        for rule in household_data["rules"]:
            session.add(Rule(
                household_id=household_values["id"],
                member_id=rule.get("member_id"),
                type=rule["type"],
                value=rule["value"],
                weekday=rule.get("weekday"),
                dates=json.dumps(rule["dates"], ensure_ascii=False) if rule.get("dates") is not None else None,
                note=rule.get("note", ""),
                active=rule.get("active", True),
            ))
        for item_id, pantry in pantry_data.items():
            metadata = items.get(item_id)
            if metadata is None:
                raise ValueError(f"Pantry item {item_id} is missing from data/items.json")
            session.add(PantryItemRow(
                household_id=household_values["id"],
                item_id=item_id,
                qty=pantry["qty"],
                unit=metadata["unit"],
                daily_use=pantry["daily_use"],
                confidence=pantry["confidence"],
                last_confirmed=pantry["last_confirmed"],
            ))
        session.add(PaymentHold(
            household_id=household_values["id"],
            pinelabs_order_id=str(hold_values.get("pinelabs_order_id", "mock-hold")),
            amount_inr=hold_values["amount_inr"],
            spent_inr=hold_values.get("spent_inr", 0),
            status=hold_values["status"],
            week_start=hold_values.get("week_start", _week_start(today)),
        ))
        session.add(DemoFlags(
            id=1,
            pincode_ok=flags["pincode_ok"],
            out_of_stock=json.dumps(flags["out_of_stock"]),
            rider_available=flags["rider_available"],
            today=flags["today"],
        ))
        session.commit()
