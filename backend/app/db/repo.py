"""Domain data access layer (PRD Section 9.3). Owner: P4."""
from __future__ import annotations

import json
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

from sqlalchemy import delete, func, insert, literal
from sqlmodel import select

from app.brain.pantry import daily_decay
from app.config import DATA_DIR
from app.contracts import (
    Dish, DraftOrder, GuardrailBlock, Menu, OrderLine, PantryItem,
)
from app.db.models import (
    DemoFlags, DishHistory, Escalation, Household, Member, Notification, Order,
    PantryItemRow, PaymentHold, Rule, RuleProposal, UsageEvent,
)
from app.db.session import get_session


def _read_json(filename: str) -> Any:
    with (DATA_DIR / filename).open(encoding="utf-8") as file:
        return json.load(file)


def _json_value(raw: str | None, default: Any) -> Any:
    return json.loads(raw) if raw is not None else default


def _dict(model: Any) -> dict:
    return model.model_dump()


@lru_cache(maxsize=1)
def _items_data() -> dict[str, dict]:
    return {entry["item_id"]: entry for entry in _read_json("items.json")}


@lru_cache(maxsize=1)
def _dishes_data() -> list[Dish]:
    return [Dish(**entry) for entry in _read_json("dishes.json")]


@lru_cache(maxsize=1)
def _catalog_data() -> dict:
    return _read_json("catalog.json")


def get_household(hid: int = 1) -> dict:
    with get_session() as session:
        household = session.get(Household, hid)
        if household is None:
            raise LookupError(f"Household {hid} does not exist")
        return _dict(household)


def get_members(hid: int = 1) -> list[dict]:
    with get_session() as session:
        members = session.exec(
            select(Member).where(Member.household_id == hid).order_by(Member.id)
        ).all()
        return [
            {**_dict(member), "likes": _json_value(member.likes, []),
             "dislikes": _json_value(member.dislikes, [])}
            for member in members
        ]


def get_rules(hid: int = 1) -> list[dict]:
    with get_session() as session:
        rules = session.exec(
            select(Rule)
            .where(Rule.household_id == hid, Rule.active.is_(True))
            .order_by(Rule.id)
        ).all()
        return [
            {**_dict(rule), "dates": _json_value(rule.dates, None)}
            for rule in rules
        ]


def get_settings(hid: int = 1) -> dict:
    with get_session() as session:
        rules = session.exec(
            select(Rule)
            .where(Rule.household_id == hid)
            .order_by(Rule.id)
        ).all()
    return {
        "household": get_household(hid),
        "members": get_members(hid),
        "rules": [
            {**_dict(rule), "dates": _json_value(rule.dates, None)}
            for rule in rules
        ],
    }


def update_settings(
    hid: int,
    household_values: dict,
    members: list[dict],
    rules: list[dict],
) -> dict:
    allowed_household_fields = {
        "name", "cook_name", "cook_phone", "cook_salutation", "call_time",
        "pincode", "auto_limit_inr", "weekly_budget_inr", "language",
    }
    unknown = set(household_values) - allowed_household_fields
    if unknown:
        raise ValueError(f"Unsupported household fields: {', '.join(sorted(unknown))}")
    member_ids = [member["id"] for member in members]
    if len(member_ids) != len(set(member_ids)):
        raise ValueError("Member ids must be unique")
    if any(rule.get("member_id") not in (None, *member_ids) for rule in rules):
        raise ValueError("A rule references a member outside this household")

    with get_session() as session:
        household = session.get(Household, hid)
        if household is None:
            raise LookupError(f"Household {hid} does not exist")
        for name, value in household_values.items():
            setattr(household, name, value)
        session.exec(delete(Member).where(Member.household_id == hid))
        session.exec(delete(Rule).where(Rule.household_id == hid))
        for member in members:
            session.add(Member(
                id=member["id"],
                household_id=hid,
                name=member["name"],
                age=member["age"],
                likes=json.dumps(member.get("likes", []), ensure_ascii=False),
                dislikes=json.dumps(member.get("dislikes", []), ensure_ascii=False),
            ))
        for rule in rules:
            dates = rule.get("dates")
            session.add(Rule(
                household_id=hid,
                member_id=rule.get("member_id"),
                type=rule["type"],
                value=rule["value"],
                weekday=rule.get("weekday"),
                dates=json.dumps(dates, ensure_ascii=False) if dates is not None else None,
                note=rule.get("note", ""),
                active=rule.get("active", True),
            ))
        session.add(household)
        session.commit()
    return get_settings(hid)


def _pantry_items(hid: int, target: date | None = None) -> list[PantryItem]:
    metadata = _items_data()
    with get_session() as session:
        rows = session.exec(
            select(PantryItemRow)
            .where(PantryItemRow.household_id == hid)
            .order_by(PantryItemRow.id)
        ).all()
        last_decay_dates = (
            dict(session.exec(
                select(UsageEvent.item_id, func.max(UsageEvent.date))
                .where(
                    UsageEvent.household_id == hid,
                    UsageEvent.source == "decay",
                )
                .group_by(UsageEvent.item_id)
            ).all())
            if target is not None else {}
        )
    result = []
    for row in rows:
        item = metadata.get(row.item_id)
        if item is None:
            raise ValueError(f"Pantry item {row.item_id} is missing from data/items.json")
        days_left = row.qty / row.daily_use if row.daily_use > 0 else 99
        pantry_item = PantryItem(
            item_id=row.item_id,
            name_en=item["name_en"],
            name_hi=item["name_hi"],
            qty=row.qty,
            unit=row.unit,
            daily_use=row.daily_use,
            confidence=row.confidence,
            last_confirmed=row.last_confirmed,
            days_left=days_left,
        )
        if target is not None:
            last_confirmed = date.fromisoformat(row.last_confirmed)
            last_decay_text = last_decay_dates.get(row.item_id)
            last_decay = (
                date.fromisoformat(last_decay_text)
                if last_decay_text else last_confirmed
            )
            base_date = max(last_confirmed, last_decay)
            days = (target - base_date).days
            if days > 0:
                pantry_item = daily_decay([pantry_item], days)[0]
        result.append(pantry_item)
    return result


def get_pantry(hid: int = 1) -> list[PantryItem]:
    return _pantry_items(hid)


def get_pantry_current(today: str | None = None, hid: int = 1) -> list[PantryItem]:
    flags = get_demo_flags()
    target = date.fromisoformat(today or flags["today"] or date.today().isoformat())
    return _pantry_items(hid, target)


def advance_pantry(today: str | None = None, hid: int = 1) -> int:
    """Apply estimated consumption once for each elapsed day since the last update."""
    flags = get_demo_flags()
    target = date.fromisoformat(today or flags["today"] or date.today().isoformat())
    metadata = _items_data()
    with get_session() as session:
        rows = session.exec(
            select(PantryItemRow).where(PantryItemRow.household_id == hid)
        ).all()
        last_decay_dates = dict(session.exec(
            select(UsageEvent.item_id, func.max(UsageEvent.date))
            .where(
                UsageEvent.household_id == hid,
                UsageEvent.source == "decay",
            )
            .group_by(UsageEvent.item_id)
        ).all())
        changed_count = 0
        for row in rows:
            last_confirmed = date.fromisoformat(row.last_confirmed)
            last_decay = last_decay_dates.get(row.item_id)
            base_date = max(
                last_confirmed,
                date.fromisoformat(last_decay) if last_decay else last_confirmed,
            )
            days = (target - base_date).days
            if days <= 0:
                continue
            item_meta = metadata.get(row.item_id)
            if item_meta is None:
                raise ValueError(f"Pantry item {row.item_id} is missing from data/items.json")
            before = row.qty
            item = PantryItem(
                item_id=row.item_id,
                name_en=item_meta["name_en"],
                name_hi=item_meta["name_hi"],
                qty=row.qty,
                unit=row.unit,
                daily_use=row.daily_use,
                confidence=row.confidence,
                last_confirmed=row.last_confirmed,
                days_left=row.qty / row.daily_use if row.daily_use > 0 else 99,
            )
            updated = daily_decay([item], days)[0]
            row.qty = round(updated.qty, 4)
            row.confidence = updated.confidence
            session.add(row)
            session.add(UsageEvent(
                household_id=hid,
                item_id=row.item_id,
                date=target.isoformat(),
                qty_before=before,
                qty_after=row.qty,
                source="decay",
            ))
            changed_count += 1
        session.commit()
        return changed_count


def update_pantry_item(
    item_id: str, qty: float | None = None, daily_use: float | None = None,
    hid: int = 1,
) -> PantryItem:
    if qty is not None and qty < 0:
        raise ValueError("Pantry quantity cannot be negative")
    if daily_use is not None and daily_use < 0:
        raise ValueError("Daily use cannot be negative")
    metadata = _items_data().get(item_id)
    if metadata is None:
        raise LookupError(f"Unknown pantry item: {item_id}")
    advance_pantry(hid=hid)
    today = get_demo_flags()["today"] or date.today().isoformat()
    with get_session() as session:
        row = session.exec(
            select(PantryItemRow).where(
                PantryItemRow.household_id == hid,
                PantryItemRow.item_id == item_id,
            )
        ).first()
        if row is None:
            raise LookupError(f"Pantry item {item_id} does not exist for household {hid}")
        qty_before = row.qty
        if qty is not None:
            row.qty = qty
        if daily_use is not None:
            row.daily_use = daily_use
        row.last_confirmed = today
        session.add(row)
        session.add(UsageEvent(
            household_id=hid,
            item_id=item_id,
            date=row.last_confirmed,
            qty_before=qty_before,
            qty_after=row.qty,
            source="manual",
        ))
        session.commit()
        return PantryItem(
            item_id=item_id,
            name_en=metadata["name_en"],
            name_hi=metadata["name_hi"],
            qty=row.qty,
            unit=row.unit,
            daily_use=row.daily_use,
            confidence=row.confidence,
            last_confirmed=row.last_confirmed,
            days_left=row.qty / row.daily_use if row.daily_use > 0 else 99,
        )


def save_pantry(items: list[PantryItem], source: str, hid: int = 1) -> None:
    projected = (
        {item.item_id: item for item in get_pantry(hid)}
        if source == "cook" else {}
    )
    with get_session() as session:
        last_decay_dates = dict(session.exec(
            select(UsageEvent.item_id, func.max(UsageEvent.date))
            .where(
                UsageEvent.household_id == hid,
                UsageEvent.source == "decay",
            )
            .group_by(UsageEvent.item_id)
        ).all())
        for item in items:
            row = session.exec(
                select(PantryItemRow).where(
                    PantryItemRow.household_id == hid,
                    PantryItemRow.item_id == item.item_id,
                )
            ).first()
            qty_before = row.qty if row is not None else 0
            if row is None:
                row = PantryItemRow(
                    household_id=hid,
                    item_id=item.item_id,
                    qty=item.qty,
                    unit=item.unit,
                    daily_use=item.daily_use,
                    confidence=item.confidence,
                    last_confirmed=item.last_confirmed,
                )
                daily_use = item.daily_use
                changed = True
            else:
                projection = projected.get(item.item_id)
                if (
                    source == "cook"
                    and item.last_confirmed == row.last_confirmed
                    and projection is not None
                    and item.qty == projection.qty
                    and item.confidence == projection.confidence
                    and item.daily_use == projection.daily_use
                ):
                    continue
                qty_before_update = row.qty
                daily_use_before = row.daily_use
                confidence_before = row.confidence
                last_confirmed_before = row.last_confirmed
                daily_use = row.daily_use
                if source == "cook" and item.last_confirmed != row.last_confirmed:
                    try:
                        elapsed_days = (
                            date.fromisoformat(item.last_confirmed)
                            - date.fromisoformat(row.last_confirmed)
                        ).days
                    except ValueError:
                        elapsed_days = 0
                    if 0 < elapsed_days <= 30 and item.confidence >= 0.6:
                        last_decay_text = last_decay_dates.get(item.item_id)
                        decayed = False
                        if last_decay_text:
                            last_decay = date.fromisoformat(last_decay_text)
                            decayed = (
                                date.fromisoformat(row.last_confirmed) < last_decay
                                <= date.fromisoformat(item.last_confirmed)
                            )
                        estimated_start = row.qty + (
                            row.daily_use * elapsed_days if decayed else 0
                        )
                        consumed = estimated_start - item.qty
                        if consumed >= 0:
                            observed_daily_use = consumed / elapsed_days
                            daily_use = (
                                0.75 * row.daily_use + 0.25 * observed_daily_use
                            )
                elif source != "cook":
                    daily_use = item.daily_use
                row.qty = round(item.qty, 4)
                row.unit = item.unit
                row.daily_use = daily_use
                row.confidence = item.confidence
                row.last_confirmed = item.last_confirmed
                changed = (
                    qty_before_update != row.qty
                    or daily_use_before != row.daily_use
                    or confidence_before != row.confidence
                    or last_confirmed_before != row.last_confirmed
                )
            session.add(row)
            if changed:
                session.add(UsageEvent(
                    household_id=hid,
                    item_id=item.item_id,
                    date=item.last_confirmed,
                    qty_before=qty_before,
                    qty_after=item.qty,
                    source=source,
                ))
        session.commit()


def get_dishes() -> list[Dish]:
    return list(_dishes_data())


def get_items_meta() -> dict:
    return deepcopy(_items_data())


def get_catalog() -> dict:
    catalog = deepcopy(_catalog_data())
    flags = get_demo_flags()
    unavailable = set(flags["out_of_stock"])
    for item_id, item in catalog.items():
        item["in_stock"] = item_id not in unavailable
    return catalog


def get_history(days: int, hid: int = 1) -> list[dict]:
    if days < 0:
        raise ValueError("days cannot be negative")
    with get_session() as session:
        flags = session.get(DemoFlags, 1)
        today_text = flags.today if flags and flags.today else date.today().isoformat()
        cutoff = (date.fromisoformat(today_text) - timedelta(days=days)).isoformat()
        rows = session.exec(
            select(DishHistory)
            .where(DishHistory.household_id == hid, DishHistory.date >= cutoff)
            .order_by(DishHistory.date.desc(), DishHistory.id.desc())
        ).all()
        return [_dict(row) for row in rows]


def add_history(date: str, menu: Menu, hid: int = 1) -> None:
    with get_session() as session:
        session.add(DishHistory(
            household_id=hid,
            date=date,
            main_id=menu.main.id,
            side_id=menu.side.id,
            staple_id=menu.staple.id,
        ))
        session.commit()


def get_hold(hid: int = 1) -> dict | None:
    with get_session() as session:
        hold = session.exec(
            select(PaymentHold)
            .where(PaymentHold.household_id == hid)
            .order_by(PaymentHold.id.desc())
        ).first()
        if hold is None:
            return None
        return {
            "id": hold.id,
            "status": hold.status,
            "amount_inr": hold.amount_inr,
            "spent_inr": hold.spent_inr,
            "remaining_inr": (
                max(0, hold.amount_inr - hold.spent_inr)
                if hold.status == "AUTHORIZED" else 0
            ),
        }


def create_payment_hold(
    provider_order_id: str, amount_inr: float, status: str, week_start: str,
    hid: int = 1,
) -> int:
    if amount_inr <= 0:
        raise ValueError("Payment hold amount must be positive")
    if status not in {"CREATED", "AUTHORIZED"}:
        raise ValueError(f"Invalid initial payment hold status: {status}")
    with get_session() as session:
        hold = PaymentHold(
            household_id=hid,
            pinelabs_order_id=provider_order_id,
            amount_inr=amount_inr,
            status=status,
            week_start=week_start,
        )
        session.add(hold)
        session.commit()
        session.refresh(hold)
        return hold.id


def get_hold_by_provider_order_id(provider_order_id: str) -> dict | None:
    with get_session() as session:
        hold = session.exec(
            select(PaymentHold).where(
                PaymentHold.pinelabs_order_id == provider_order_id
            )
        ).first()
        return _dict(hold) if hold else None


def get_latest_hold_record(hid: int = 1) -> dict | None:
    with get_session() as session:
        hold = session.exec(
            select(PaymentHold)
            .where(PaymentHold.household_id == hid)
            .order_by(PaymentHold.id.desc())
        ).first()
        return _dict(hold) if hold else None


def set_payment_hold_status(hold_id: int, status: str) -> dict:
    if status not in {"CREATED", "AUTHORIZED", "CAPTURED", "FAILED", "CANCELLED"}:
        raise ValueError(f"Invalid payment hold status: {status}")
    with get_session() as session:
        hold = session.get(PaymentHold, hold_id)
        if hold is None:
            raise LookupError(f"Payment hold {hold_id} does not exist")
        allowed_transitions = {
            "CREATED": {"CREATED", "AUTHORIZED", "FAILED", "CANCELLED"},
            "AUTHORIZED": {"AUTHORIZED", "CAPTURED", "CANCELLED"},
            "CAPTURED": {"CAPTURED"},
            "FAILED": {"FAILED"},
            "CANCELLED": {"CANCELLED"},
        }
        if status not in allowed_transitions.get(hold.status, set()):
            raise ValueError(
                f"Payment hold cannot transition from {hold.status} to {status}"
            )
        hold.status = status
        session.add(hold)
        session.commit()
        session.refresh(hold)
        return _dict(hold)


def add_spend(amount_inr: float, hid: int = 1) -> None:
    if amount_inr < 0:
        raise ValueError("Spend cannot be negative")
    with get_session() as session:
        hold = session.exec(
            select(PaymentHold)
            .where(PaymentHold.household_id == hid)
            .order_by(PaymentHold.id.desc())
        ).first()
        if hold is None:
            raise LookupError(f"Household {hid} has no payment hold")
        hold.spent_inr += amount_inr
        session.add(hold)
        session.commit()


def _lines_total(lines: list[OrderLine]) -> float:
    return sum(line.price_inr for line in lines)


def _draft(order: Order) -> DraftOrder:
    return DraftOrder(
        draft_id=order.id,
        lines=[OrderLine(**line) for line in _json_value(order.lines_json, [])],
        total_inr=order.total_inr,
        skipped=_json_value(order.skipped_json, []),
    )


def create_draft(
    lines: list[OrderLine], skipped: list[dict], run_id: int, hid: int = 1
) -> DraftOrder:
    order = Order(
        household_id=hid,
        run_id=run_id,
        status="DRAFT",
        lines_json=json.dumps([line.model_dump() for line in lines]),
        skipped_json=json.dumps(skipped),
        total_inr=_lines_total(lines),
    )
    with get_session() as session:
        session.add(order)
        session.commit()
        session.refresh(order)
        return _draft(order)


def get_draft(draft_id: int) -> DraftOrder:
    with get_session() as session:
        order = session.get(Order, draft_id)
        if order is None:
            raise LookupError(f"Order {draft_id} does not exist")
        return _draft(order)


def update_draft(draft_id: int, lines: list[OrderLine]) -> DraftOrder:
    with get_session() as session:
        order = session.get(Order, draft_id)
        if order is None:
            raise LookupError(f"Order {draft_id} does not exist")
        if order.status != "DRAFT":
            raise ValueError(f"Cannot update order {draft_id} in status {order.status}")
        order.lines_json = json.dumps([line.model_dump() for line in lines])
        order.total_inr = _lines_total(lines)
        session.add(order)
        session.commit()
        session.refresh(order)
        return _draft(order)


def get_order(order_id: int) -> dict:
    with get_session() as session:
        order = session.get(Order, order_id)
        if order is None:
            raise LookupError(f"Order {order_id} does not exist")
        result = _dict(order)
        result["lines"] = _json_value(result.pop("lines_json"), [])
        result["skipped"] = _json_value(result.pop("skipped_json"), [])
        return result


def get_latest_order(hid: int = 1) -> dict | None:
    with get_session() as session:
        order = session.exec(
            select(Order)
            .where(Order.household_id == hid)
            .order_by(Order.created_at.desc(), Order.id.desc())
        ).first()
        if order is None:
            return None
        result = _dict(order)
        result["lines"] = _json_value(result.pop("lines_json"), [])
        result["skipped"] = _json_value(result.pop("skipped_json"), [])
        return result


def get_orders(hid: int = 1, limit: int = 100) -> list[dict]:
    if not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500")
    with get_session() as session:
        orders = session.exec(
            select(Order)
            .where(Order.household_id == hid)
            .order_by(Order.created_at.desc(), Order.id.desc())
            .limit(limit)
        ).all()
        result = []
        for order in orders:
            row = _dict(order)
            row["lines"] = _json_value(row.pop("lines_json"), [])
            row.pop("skipped_json", None)
            result.append(row)
        return result


def set_order_status(order_id: int, status: str, **fields: Any) -> None:
    allowed_fields = {
        "decision_reason", "shop_order_id", "waybill", "shipment_status",
        "total_inr", "lines_json", "skipped_json",
    }
    unknown = set(fields) - allowed_fields
    if unknown:
        raise ValueError(f"Unsupported order fields: {', '.join(sorted(unknown))}")
    with get_session() as session:
        order = session.get(Order, order_id)
        if order is None:
            raise LookupError(f"Order {order_id} does not exist")
        order.status = status
        for name, value in fields.items():
            if name in {"lines_json", "skipped_json"} and not isinstance(value, str):
                value = json.dumps(value)
            setattr(order, name, value)
        session.add(order)
        session.commit()


def record_order_placement(
    order_id: int,
    shop_order_id: str,
    waybill: str | None = None,
    shipment_status: str | None = None,
    decision_reason: str | None = None,
) -> dict:
    """Atomically mark an order placed and debit its authorized payment hold.

    decision_reason is the sentence shown to the family ("because ..."); the old fixed "OK" is the fallback."""
    with get_session() as session:
        order = session.get(Order, order_id)
        if order is None:
            raise LookupError(f"Order {order_id} does not exist")
        if order.status == "PLACED":
            return _dict(order)
        if order.status not in {"DRAFT", "PENDING_APPROVAL", "APPROVED"}:
            raise GuardrailBlock(
                "ORDER_STATE", f"Order {order_id} cannot be placed from status {order.status}."
            )
        hold = session.exec(
            select(PaymentHold)
            .where(PaymentHold.household_id == order.household_id)
            .order_by(PaymentHold.id.desc())
        ).first()
        if hold is None or hold.status != "AUTHORIZED":
            raise GuardrailBlock("NO_HOLD", "There is no authorized payment hold.")
        remaining = hold.amount_inr - hold.spent_inr
        if order.total_inr > remaining:
            raise GuardrailBlock(
                "OVER_BUDGET", "The order exceeds the remaining weekly payment hold."
            )
        hold.spent_inr += order.total_inr
        order.status = "PLACED"
        order.shop_order_id = shop_order_id
        order.waybill = waybill
        order.shipment_status = shipment_status
        order.decision_reason = decision_reason or "OK"
        session.add(hold)
        session.add(order)
        session.commit()
        session.refresh(order)
        return _dict(order)


def record_delivery(order_id: int) -> dict:
    """Apply one delivered order to pantry state once, in the same DB transaction."""
    metadata = _items_data()
    flags = get_demo_flags()
    today = flags["today"] or date.today().isoformat()
    order_record = get_order(order_id)
    if (
        order_record["status"] == "DELIVERED"
        and order_record["shipment_status"] == "DELIVERED"
    ):
        return order_record
    if order_record["status"] != "PLACED":
        raise ValueError(f"Order {order_id} must be PLACED before delivery")
    advance_pantry(today, order_record["household_id"])
    with get_session() as session:
        order = session.get(Order, order_id)
        if order is None:
            raise LookupError(f"Order {order_id} does not exist")
        if order.status == "DELIVERED" and order.shipment_status == "DELIVERED":
            return _dict(order)
        if order.status != "PLACED":
            raise ValueError(f"Order {order_id} must be PLACED before delivery")

        for line in _json_value(order.lines_json, []):
            item_id = line["item_id"]
            item = metadata.get(item_id)
            row = session.exec(
                select(PantryItemRow).where(
                    PantryItemRow.household_id == order.household_id,
                    PantryItemRow.item_id == item_id,
                )
            ).first()
            if item is None or row is None:
                raise LookupError(f"Cannot deliver unknown pantry item: {item_id}")
            pack_size = item.get("pack_size")
            qty_packs = line["qty_packs"]
            if not isinstance(pack_size, (int, float)) or pack_size <= 0 or qty_packs <= 0:
                raise ValueError(f"Invalid delivery quantity for {item_id}")
            qty_before = row.qty
            row.qty += qty_packs * pack_size
            row.confidence = 0.95
            row.last_confirmed = today
            session.add(row)
            session.add(UsageEvent(
                household_id=order.household_id,
                item_id=item_id,
                date=today,
                qty_before=qty_before,
                qty_after=row.qty,
                source="delivery",
            ))
        order.shipment_status = "DELIVERED"
        order.status = "DELIVERED"
        session.add(order)
        session.commit()
        session.refresh(order)
        return _dict(order)


def set_shipment(order_id: int, waybill: str, status: str) -> dict:
    if status not in {"ASSIGNED", "UNASSIGNED"}:
        raise ValueError(f"Invalid mock shipment status: {status}")
    with get_session() as session:
        order = session.get(Order, order_id)
        if order is None:
            raise LookupError(f"Order {order_id} does not exist")
        if order.status != "PLACED":
            raise ValueError(f"Order {order_id} must be PLACED before shipment")
        if order.waybill:
            return _dict(order)
        order.waybill = waybill
        order.shipment_status = status
        session.add(order)
        session.commit()
        session.refresh(order)
        return _dict(order)


def create_escalation(
    kind: str, message: str, run_id: int, order_id: int | None, hid: int = 1
) -> int:
    with get_session() as session:
        escalation = Escalation(
            household_id=hid, run_id=run_id, order_id=order_id,
            kind=kind, message=message,
        )
        session.add(escalation)
        session.commit()
        session.refresh(escalation)
        return escalation.id


def get_open_escalation(hid: int = 1) -> dict | None:
    with get_session() as session:
        escalation = session.exec(
            select(Escalation)
            .where(Escalation.household_id == hid, Escalation.status == "OPEN")
            .order_by(Escalation.created_at.desc(), Escalation.id.desc())
        ).first()
        return _dict(escalation) if escalation else None


def get_escalation(escalation_id: int) -> dict | None:
    with get_session() as session:
        escalation = session.get(Escalation, escalation_id)
        return _dict(escalation) if escalation else None


def get_latest_escalation(hid: int = 1) -> dict | None:
    with get_session() as session:
        escalation = session.exec(
            select(Escalation)
            .where(Escalation.household_id == hid)
            .order_by(Escalation.created_at.desc(), Escalation.id.desc())
        ).first()
        return _dict(escalation) if escalation else None


def has_approved_escalation(order_id: int) -> bool:
    with get_session() as session:
        escalation = session.exec(
            select(Escalation).where(
                Escalation.order_id == order_id,
                Escalation.kind == "APPROVE_ORDER",
                Escalation.status == "APPROVED",
            )
        ).first()
        return escalation is not None


def resolve_escalation(
    escalation_id: int, status: str, comment: str | None
) -> dict:
    if status not in {"APPROVED", "REJECTED", "EXPIRED"}:
        raise ValueError(f"Invalid escalation resolution status: {status}")
    with get_session() as session:
        escalation = session.get(Escalation, escalation_id)
        if escalation is None:
            raise LookupError(f"Escalation {escalation_id} does not exist")
        if escalation.status != "OPEN":
            raise ValueError(f"Escalation {escalation_id} is already {escalation.status}")
        escalation.status = status
        escalation.comment = comment
        escalation.resolved_at = datetime.now(timezone.utc)
        session.add(escalation)
        if escalation.kind == "APPROVE_ORDER" and escalation.order_id is not None:
            order = session.get(Order, escalation.order_id)
            if order is None:
                raise LookupError(f"Order {escalation.order_id} does not exist")
            order.status = "APPROVED" if status == "APPROVED" else "REJECTED"
            session.add(order)
        session.commit()
        session.refresh(escalation)
        return _dict(escalation)


def add_notification(
    message: str, kind: str, run_id: int, hid: int = 1,
    channels: list[str] | None = None, max_per_run: int | None = None,
) -> int | None:
    channel_json = json.dumps(channels or ["app"])
    with get_session() as session:
        if max_per_run is not None:
            count = (
                select(func.count())
                .select_from(Notification)
                .where(
                    Notification.household_id == hid,
                    Notification.run_id == run_id,
                )
                .scalar_subquery()
            )
            values = select(
                literal(hid),
                literal(run_id),
                literal(message),
                literal(kind),
                literal(channel_json),
                literal(datetime.now(timezone.utc)),
            ).where(count < max_per_run)
            statement = insert(Notification).from_select(
                ["household_id", "run_id", "message", "kind", "channels", "created_at"],
                values,
            ).returning(Notification.id)
            notification_id = session.exec(statement).scalar_one_or_none()
            if notification_id is None:
                return None
            session.commit()
            return notification_id

        notification = Notification(
            household_id=hid, run_id=run_id, message=message, kind=kind,
            channels=channel_json,
        )
        session.add(notification)
        session.commit()
        session.refresh(notification)
        return notification.id


def get_notifications(hid: int = 1, limit: int = 20) -> list[dict]:
    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")
    with get_session() as session:
        notifications = session.exec(
            select(Notification)
            .where(Notification.household_id == hid)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
            .limit(limit)
        ).all()
        result = []
        for notification in notifications:
            row = _dict(notification)
            row["channels"] = _json_value(row["channels"], [])
            result.append(row)
        return result


def count_notifications_for_run(run_id: int, hid: int = 1) -> int:
    with get_session() as session:
        return len(session.exec(
            select(Notification).where(
                Notification.household_id == hid,
                Notification.run_id == run_id,
            )
        ).all())


def set_notification_channels(notification_id: int, channels: list[str]) -> None:
    with get_session() as session:
        notification = session.get(Notification, notification_id)
        if notification is None:
            raise LookupError(f"Notification {notification_id} does not exist")
        notification.channels = json.dumps(channels)
        session.add(notification)
        session.commit()


def create_rule_proposal(
    run_id: int, member_name: str | None, type: str, value: str,
    weekday: int | None, reason: str, hid: int = 1,
) -> int:
    with get_session() as session:
        proposal = RuleProposal(
            household_id=hid, run_id=run_id, member_name=member_name,
            type=type, value=value, weekday=weekday, reason=reason,
        )
        session.add(proposal)
        session.commit()
        session.refresh(proposal)
        return proposal.id


def get_rule_proposals(hid: int = 1) -> list[dict]:
    with get_session() as session:
        proposals = session.exec(
            select(RuleProposal)
            .where(RuleProposal.household_id == hid)
            .order_by(RuleProposal.created_at.desc(), RuleProposal.id.desc())
        ).all()
        return [_dict(proposal) for proposal in proposals]


def resolve_rule_proposal(proposal_id: int, accepted: bool) -> dict:
    with get_session() as session:
        proposal = session.get(RuleProposal, proposal_id)
        if proposal is None:
            raise LookupError(f"Rule proposal {proposal_id} does not exist")
        if proposal.status != "PENDING":
            raise ValueError(f"Rule proposal {proposal_id} is already {proposal.status}")
        if accepted:
            member_id = None
            if proposal.member_name:
                members = session.exec(
                    select(Member).where(
                        Member.household_id == proposal.household_id,
                        func.lower(Member.name) == proposal.member_name.casefold(),
                    )
                ).all()
                if len(members) != 1:
                    raise ValueError(
                        f"Cannot uniquely match proposal member {proposal.member_name!r}"
                    )
                member_id = members[0].id
            session.add(Rule(
                household_id=proposal.household_id,
                member_id=member_id,
                type=proposal.type,
                value=proposal.value,
                weekday=proposal.weekday,
                note=proposal.reason,
            ))
            proposal.status = "ACCEPTED"
        else:
            proposal.status = "REJECTED"
        session.add(proposal)
        session.commit()
        session.refresh(proposal)
        return _dict(proposal)


def get_demo_flags() -> dict:
    with get_session() as session:
        flags = session.get(DemoFlags, 1)
        if flags is None:
            return {
                "pincode_ok": True, "out_of_stock": [],
                "rider_available": True, "today": None,
            }
        return {
            "pincode_ok": flags.pincode_ok,
            "out_of_stock": _json_value(flags.out_of_stock, []),
            "rider_available": flags.rider_available,
            "today": flags.today,
        }


def set_demo_flags(**flags: Any) -> dict:
    allowed = {"pincode_ok", "out_of_stock", "rider_available", "today"}
    unknown = set(flags) - allowed
    if unknown:
        raise ValueError(f"Unsupported demo flags: {', '.join(sorted(unknown))}")
    with get_session() as session:
        row = session.get(DemoFlags, 1)
        if row is None:
            row = DemoFlags()
        for name, value in flags.items():
            if name == "out_of_stock":
                value = json.dumps(value)
            setattr(row, name, value)
        session.add(row)
        session.commit()
        session.refresh(row)
        return {
            "pincode_ok": row.pincode_ok,
            "out_of_stock": _json_value(row.out_of_stock, []),
            "rider_available": row.rider_available,
            "today": row.today,
        }
