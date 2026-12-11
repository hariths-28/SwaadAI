"""Pure pantry calculations (PRD Sections 9.2 and 13.1).

Owner: P4. Edit only if you are P4 (PRD Section 7.2).
"""
from __future__ import annotations

from datetime import date

from app.contracts import Dish, OrderLine, PantryItem, StockReport

_PACK_SIZES = {
    "atta": 5, "rice": 5, "toor_dal": 1, "moong_dal": 1, "rajma": 1,
    "chana": 1, "potato": 2, "onion": 2, "tomato": 1, "cauliflower": 1,
    "spinach": 1, "paneer": 200, "milk": 1, "curd": 400, "oil": 1,
    "ghee": 500, "salt": 1, "sugar": 1, "besan": 1, "eggs": 12,
    "chicken": 1,
}
_UNIT_FACTORS = {
    ("kg", "g"): 1000, ("g", "kg"): 0.001,
    ("l", "ml"): 1000, ("ml", "l"): 0.001,
}


def _days_left(item: PantryItem) -> float:
    return item.qty / item.daily_use if item.daily_use > 0 else 99


def _quantity_in_base_unit(qty: float, source_unit: str | None, target_unit: str) -> float:
    if source_unit is None or source_unit == target_unit:
        return qty
    factor = _UNIT_FACTORS.get((source_unit, target_unit))
    if factor is None:
        raise ValueError(f"Cannot convert {source_unit} to pantry unit {target_unit}")
    return qty * factor


def apply_reports(
    pantry: list[PantryItem], reports: list[StockReport], today: str
) -> list[PantryItem]:
    """Apply cook-reported quantities or levels without mutating the input."""
    updated = {item.item_id: item for item in pantry}
    for report in reports:
        item = updated.get(report.item_id)
        if item is None:
            raise ValueError(f"Stock report references unknown pantry item: {report.item_id}")
        if not 0 <= report.confidence <= 1:
            raise ValueError("Stock report confidence must be between 0 and 1")
        if report.qty is not None:
            if report.qty < 0:
                raise ValueError("Stock report quantity cannot be negative")
            qty = _quantity_in_base_unit(report.qty, report.unit, item.unit)
        elif report.level is not None:
            pack_size = _PACK_SIZES.get(report.item_id)
            if pack_size is None:
                raise ValueError(f"No pack size is defined for {report.item_id}")
            level_qty = {
                "empty": 0,
                "low": 0.2 * pack_size,
                "half": 0.5 * pack_size,
                "enough": max(item.qty, 3 * item.daily_use),
                "full": pack_size,
            }
            qty = level_qty[report.level]
        else:
            raise ValueError("Stock report must include a quantity or level")
        changed = item.model_copy(update={
            "qty": qty,
            "confidence": report.confidence,
            "last_confirmed": today,
        })
        updated[report.item_id] = changed.model_copy(update={"days_left": _days_left(changed)})
    return [updated[item.item_id] for item in pantry]


def daily_decay(pantry: list[PantryItem], days: int = 1) -> list[PantryItem]:
    """Consume estimated daily use while reducing confidence for stale estimates."""
    if days < 0:
        raise ValueError("days cannot be negative")
    result = []
    for item in pantry:
        changed = item.model_copy(update={
            "qty": round(max(0, item.qty - item.daily_use * days), 4),
            "confidence": item.confidence * (0.85 ** days),
        })
        result.append(changed.model_copy(update={"days_left": _days_left(changed)}))
    return result


def pick_questions(
    pantry: list[PantryItem],
    candidate_dishes: list[Dish],
    exclude: list[str],
    max_q: int = 2,
) -> list[str]:
    """Prioritize uncertain, soon-to-run-out ingredients used by allowed dishes."""
    if max_q <= 0:
        return []
    relevant_ids = {
        item_id
        for dish in candidate_dishes
        for item_id in dish.ingredients
    }
    excluded = set(exclude)
    candidates = [
        item for item in pantry
        if item.item_id in relevant_ids
        and item.item_id not in excluded
        and item.confidence < 0.7     # same bar as decide(): below it the family gets asked
        and item.days_left < 4
    ]
    candidates.sort(key=lambda item: (item.confidence, item.days_left, item.item_id))
    return [item.item_id for item in candidates[:max_q]]


def add_delivery(
    pantry: list[PantryItem], lines: list[OrderLine], items_meta: dict,
    today: str | None = None,
) -> list[PantryItem]:
    """Add delivered packs to tracked pantry items and restore their confidence."""
    confirmed_date = today or date.today().isoformat()
    updated = {item.item_id: item for item in pantry}
    for line in lines:
        item = updated.get(line.item_id)
        metadata = items_meta.get(line.item_id)
        if item is None or metadata is None:
            raise ValueError(f"Cannot apply delivery for unknown item: {line.item_id}")
        pack_size = metadata.get("pack_size")
        if not isinstance(pack_size, (int, float)) or pack_size <= 0:
            raise ValueError(f"Invalid pack size for {line.item_id}")
        if line.qty_packs < 0:
            raise ValueError("Delivered pack count cannot be negative")
        changed = item.model_copy(update={
            "qty": item.qty + line.qty_packs * pack_size,
            "confidence": 0.95,
            "last_confirmed": confirmed_date,
        })
        updated[line.item_id] = changed.model_copy(update={"days_left": _days_left(changed)})
    return [updated[item.item_id] for item in pantry]
