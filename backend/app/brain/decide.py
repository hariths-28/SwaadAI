"""Reorder calculation and deterministic order guardrails (PRD 13.4).

Owner: P4. Edit only if you are P4 (PRD Section 7.2).
"""
from __future__ import annotations

from math import ceil

from app.contracts import Decision, OrderLine, PantryItem

_ESSENTIAL = {"atta", "rice", "toor_dal", "oil", "salt", "milk", "onion", "potato"}
_OPTIONAL = {"ghee", "paneer", "chicken", "eggs", "sugar"}


def build_reorder(
    pantry: list[PantryItem], catalog: dict, horizon_days: int = 7
) -> tuple[list[OrderLine], list[dict]]:
    """Build pack-rounded order lines for tracked items with fewer than 3 days left."""
    if horizon_days < 0:
        raise ValueError("horizon_days cannot be negative")
    lines = []
    skipped = []
    for item in pantry:
        days_left = item.qty / item.daily_use if item.daily_use > 0 else 99
        if days_left >= 3:
            continue
        product = catalog.get(item.item_id)
        if product is None:
            skipped.append({"item_id": item.item_id, "reason": "NOT_IN_CATALOG"})
            continue
        pack_size = product.get("pack_size")
        if not isinstance(pack_size, (int, float)) or pack_size <= 0:
            raise ValueError(f"Invalid catalog pack size for {item.item_id}")
        need = horizon_days * item.daily_use - item.qty
        qty_packs = max(1, ceil(need / pack_size))
        priority = (
            "essential" if item.item_id in _ESSENTIAL
            else "optional" if item.item_id in _OPTIONAL
            else "normal"
        )
        lines.append(OrderLine(
            item_id=item.item_id,
            sku=product["sku"],
            name_en=item.name_en,
            qty_packs=qty_packs,
            price_inr=qty_packs * product["price_inr"],
            priority=priority,
        ))
    return lines, skipped


def decide(
    lines: list[OrderLine],
    pantry: list[PantryItem],
    household: dict,
    hold: dict | None,
    pincode_ok: bool,
    catalog: dict,
    approved: bool = False,
) -> Decision:
    """Choose whether an order may proceed, returning the first guardrail reason."""
    total = sum(line.price_inr for line in lines)

    def result(action: str, code: str, text: str) -> Decision:
        return Decision(action=action, total_inr=total, reason_code=code, reason_text=text)

    if not lines:
        return result("none", "NOTHING_NEEDED", "No groceries need reordering today.")
    if any(line.item_id not in catalog for line in lines):
        return result("ask_family", "NOT_IN_CATALOG", "One or more requested items are not in the catalog.")
    if any(not catalog[line.item_id].get("in_stock", True) for line in lines):
        return result("ask_family", "OUT_OF_STOCK", "One or more requested items are out of stock.")
    if not pincode_ok:
        return result("ask_family", "PINCODE", "Delivery is not available for this household's pincode.")
    if not hold or hold.get("status") != "AUTHORIZED":
        return result("ask_family", "NO_HOLD", "There is no authorized payment hold for this order.")

    remaining = hold.get("remaining_inr")
    if remaining is None:
        remaining = hold.get("amount_inr", 0) - hold.get("spent_inr", 0)
    if total > remaining:
        return result("ask_family", "OVER_BUDGET",
                      f"₹{total:.0f} is more than the ₹{remaining:.0f} left in this week's budget.")
    if total > household.get("auto_limit_inr", 0) and not approved:
        return result("ask_family", "OVER_LIMIT",
                      f"₹{total:.0f} is over the ₹{household.get('auto_limit_inr', 0):.0f} auto-order limit.")

    pantry_by_id = {item.item_id: item for item in pantry}
    if not approved and any(
        line.item_id not in pantry_by_id or pantry_by_id[line.item_id].confidence < 0.7
        for line in lines
    ):
        return result("ask_family", "LOW_CONFIDENCE", "Stock levels for one or more items need confirmation.")
    if approved and total > household.get("auto_limit_inr", 0):
        return result("auto", "OK", f"₹{total:.0f} is over the auto-order limit, and the family approved it.")
    return result("auto", "OK", f"₹{total:.0f} is within the auto-order limit and this week's budget.")
