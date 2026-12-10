"""Domain data access layer (PRD Section 9.3). Owner: P4."""
from __future__ import annotations

import json
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

from sqlmodel import select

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


def get_pantry(hid: int = 1) -> list[PantryItem]:
    metadata = _items_data()
    with get_session() as session:
        rows = session.exec(
            select(PantryItemRow)
            .where(PantryItemRow.household_id == hid)
            .order_by(PantryItemRow.id)
        ).all()
    result = []
    for row in rows:
        item = metadata.get(row.item_id)
        if item is None:
            raise ValueError(f"Pantry item {row.item_id} is missing from data/items.json")
        days_left = row.qty / row.daily_use if row.daily_use > 0 else 99
        result.append(PantryItem(
            item_id=row.item_id,
            name_en=item["name_en"],
            name_hi=item["name_hi"],
            qty=row.qty,
            unit=row.unit,
            daily_use=row.daily_use,
            confidence=row.confidence,
            last_confirmed=row.last_confirmed,
            days_left=days_left,
        ))
    return result


def save_pantry(items: list[PantryItem], source: str, hid: int = 1) -> None:
    today = date.today().isoformat()
    with get_session() as session:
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
            else:
                row.qty = item.qty
                row.unit = item.unit
                row.daily_use = item.daily_use
                row.confidence = item.confidence
                row.last_confirmed = item.last_confirmed
            session.add(row)
            session.add(UsageEvent(
                household_id=hid,
                item_id=item.item_id,
                date=item.last_confirmed or today,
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
            "remaining_inr": hold.amount_inr - hold.spent_inr,
        }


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


def record_order_placement(order_id: int, shop_order_id: str) -> dict:
    """Atomically mark an order placed and debit its authorized payment hold."""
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
        order.decision_reason = "OK"
        session.add(hold)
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


def add_notification(message: str, kind: str, run_id: int, hid: int = 1) -> int:
    with get_session() as session:
        notification = Notification(
            household_id=hid, run_id=run_id, message=message, kind=kind,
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
        return [_dict(notification) for notification in notifications]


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
