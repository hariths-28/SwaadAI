"""Order-building and guarded placement tools for the Ops agent.

Owner: P4. Edit only if you are P4 (PRD Section 7.2).
"""
from __future__ import annotations

import json
from datetime import date
from math import isclose

from app.brain.decide import build_reorder as build_reorder_brain, decide
from app.contracts import GuardrailBlock, OrderLine, ToolContext, ToolSpec
from app.config import DATA_DIR
from app.db import repo
from app.integrations import delhivery_mock, shop_mock


def build_reorder(ctx: ToolContext, horizon_days: int = 7) -> dict:
    if not 3 <= horizon_days <= 14:
        raise ValueError("horizon_days must be between 3 and 14")
    repo.advance_pantry(ctx.today, ctx.household_id)
    pantry = repo.get_pantry(ctx.household_id)
    catalog = repo.get_catalog()
    lines, skipped = build_reorder_brain(pantry, catalog, horizon_days)
    draft = repo.create_draft(lines, skipped, ctx.run_id, ctx.household_id)
    return {"ok": True, **draft.model_dump()}


def _check_draft_access(draft_id: int, ctx: ToolContext) -> dict:
    order = repo.get_order(draft_id)
    if order["household_id"] != ctx.household_id or order["run_id"] != ctx.root_run_id:
        raise GuardrailBlock(
            "DRAFT_ACCESS",
            "This draft was not created by the current household and Ops run.",
        )
    return order


def _evaluate(draft_id: int, ctx: ToolContext, approved: bool = False):
    _check_draft_access(draft_id, ctx)
    draft = repo.get_draft(draft_id)
    pantry = repo.get_pantry_current(ctx.today, ctx.household_id)
    household = repo.get_household(ctx.household_id)
    hold = repo.get_hold(ctx.household_id)
    catalog = repo.get_catalog()
    serviceability = delhivery_mock.check_pincode(household["pincode"])
    decision = decide(
        draft.lines,
        pantry,
        household,
        hold,
        serviceability["serviceable"],
        catalog,
        approved=approved,
    )
    return draft, decision, catalog


def check_pincode(ctx: ToolContext) -> dict:
    household = repo.get_household(ctx.household_id)
    return {"ok": True, **delhivery_mock.check_pincode(household["pincode"])}


def evaluate_order(ctx: ToolContext, draft_id: int) -> dict:
    draft, decision, catalog = _evaluate(draft_id, ctx)
    result = {"ok": True, **decision.model_dump()}
    if decision.reason_code == "OUT_OF_STOCK":
        # Name the items, so the agent knows what to look up with find_substitute.
        result["out_of_stock_item_ids"] = [
            line.item_id for line in draft.lines
            if not (catalog.get(line.item_id) or {}).get("in_stock", True)
        ]
    return result


def search_catalog(_ctx: ToolContext, query: str) -> dict:
    needle = query.strip().casefold()
    if not needle:
        raise ValueError("query cannot be empty")
    items = repo.get_items_meta()
    catalog = repo.get_catalog()
    matches = []
    for item_id, metadata in items.items():
        searchable = [
            item_id,
            metadata["name_en"],
            metadata["name_hi"],
            *metadata.get("aliases", []),
        ]
        if any(needle in value.casefold() for value in searchable):
            product = catalog.get(item_id)
            if product:
                matches.append({
                    "item_id": item_id,
                    "sku": product["sku"],
                    "name_en": metadata["name_en"],
                    "pack_size": product["pack_size"],
                    "unit": product["unit"],
                    "price_inr": product["price_inr"],
                    "in_stock": product["in_stock"],
                })
    return {"ok": True, "results": matches[:5]}


_RESTRICTIVE_ITEM_TAGS = {
    "eggs": {"egg"},
    "chicken": {"non_veg"},
}


def _item_allowed(item_id: str, ctx: ToolContext) -> bool:
    today = ctx.today or repo.get_demo_flags()["today"]
    if not today:
        today = date.today().isoformat()
    weekday = date.fromisoformat(today).weekday()
    item_tags = _RESTRICTIVE_ITEM_TAGS.get(item_id, set())
    member_ids = {member["id"] for member in repo.get_members(ctx.household_id)}
    for rule in repo.get_rules(ctx.household_id):
        applies_to_household = (
            rule.get("member_id") is None
            or rule.get("member_id") in member_ids
        )
        if not applies_to_household:
            continue
        if rule.get("type") == "exclude_ingredient" and rule.get("value") == item_id:
            return False
        if rule.get("type") == "exclude_tag" and rule.get("value") in item_tags:
            return False
        if (
            rule.get("type") == "weekday_exclude_tag"
            and rule.get("weekday") == weekday
            and rule.get("value") in item_tags
        ):
            return False
    return True


def find_substitute(ctx: ToolContext, item_id: str) -> dict:
    known_items = repo.get_items_meta()
    if item_id not in known_items:
        raise ValueError(f"Unknown canonical item: {item_id}")
    with (DATA_DIR / "substitutes.json").open(encoding="utf-8") as file:
        substitute_map = json.load(file)
    catalog = repo.get_catalog()
    metadata = repo.get_items_meta()
    candidates = []
    for entry in substitute_map.get(item_id, []):
        candidate_id = entry["item_id"]
        product = catalog.get(candidate_id)
        if (
            product is None
            or not product["in_stock"]
            or candidate_id not in metadata
            or not _item_allowed(candidate_id, ctx)
        ):
            continue
        candidates.append({
            "item_id": candidate_id,
            "name_en": metadata[candidate_id]["name_en"],
            "why": entry["why"],
            "in_stock": True,
            "price_inr": product["price_inr"],
        })
    return {"ok": True, "substitutes": candidates}


def adjust_order(
    ctx: ToolContext,
    draft_id: int,
    remove_item_ids: list[str] | None = None,
    set_qty: list[dict] | None = None,
    add: list[dict] | None = None,
) -> dict:
    order = _check_draft_access(draft_id, ctx)
    if order["status"] != "DRAFT":
        raise GuardrailBlock(
            "ORDER_STATE",
            f"Only DRAFT orders may be adjusted (current status: {order['status']}).",
        )
    removals = set(remove_item_ids or [])
    quantities: dict[str, int] = {}
    for entry in set_qty or []:
        if entry["item_id"] in quantities:
            raise ValueError(f"Duplicate set_qty item: {entry['item_id']}")
        quantities[entry["item_id"]] = entry["qty_packs"]
    additions: dict[str, int] = {}
    for entry in add or []:
        if entry["item_id"] in additions:
            raise ValueError(f"Duplicate add item: {entry['item_id']}")
        additions[entry["item_id"]] = entry["qty_packs"]

    if removals & (quantities.keys() | additions.keys()):
        raise ValueError("An item cannot be removed and also added or repriced.")
    if quantities.keys() & additions.keys():
        raise ValueError("An item cannot appear in both set_qty and add.")
    if any(not 1 <= qty <= 10 for qty in [*quantities.values(), *additions.values()]):
        raise ValueError("Order quantities must be between 1 and 10 packs.")

    catalog = repo.get_catalog()
    metadata = repo.get_items_meta()
    current = {line.item_id: line for line in repo.get_draft(draft_id).lines}
    unknown_removals = removals - current.keys()
    if unknown_removals:
        raise ValueError(f"Cannot remove items not in the draft: {', '.join(sorted(unknown_removals))}")

    for item_id, qty in quantities.items():
        if item_id not in current:
            raise ValueError(f"Cannot set quantity for an item not in the draft: {item_id}")
        current[item_id] = current[item_id].model_copy(update={
            "qty_packs": qty,
            "price_inr": qty * catalog[item_id]["price_inr"],
        })

    for item_id, qty in additions.items():
        product = catalog.get(item_id)
        if item_id not in metadata or product is None:
            raise ValueError(f"Cannot add non-catalog item: {item_id}")
        if not product["in_stock"]:
            raise GuardrailBlock(
                "OUT_OF_STOCK",
                f"{metadata[item_id]['name_en']} is currently out of stock.",
            )
        if item_id in current:
            raise ValueError(f"{item_id} is already in the draft; use set_qty.")
        if not _item_allowed(item_id, ctx):
            raise GuardrailBlock(
                "RULE_VIOLATION",
                f"{metadata[item_id]['name_en']} conflicts with an active household food rule.",
            )
        current[item_id] = OrderLine(
            item_id=item_id,
            sku=product["sku"],
            name_en=metadata[item_id]["name_en"],
            qty_packs=qty,
            price_inr=qty * product["price_inr"],
        )

    lines = [line for item_id, line in current.items() if item_id not in removals]
    lines.sort(key=lambda line: line.item_id)
    draft = repo.update_draft(draft_id, lines)
    return {"ok": True, **draft.model_dump()}


def _validate_catalog_lines(lines, catalog: dict) -> None:
    for line in lines:
        product = catalog.get(line.item_id)
        if product is None or product.get("sku") != line.sku:
            raise GuardrailBlock(
                "NOT_IN_CATALOG",
                f"{line.item_id} is not a valid catalog item for this draft.",
            )
        if not 1 <= line.qty_packs <= 10:
            raise GuardrailBlock(
                "INVALID_ORDER",
                f"{line.item_id} must have between 1 and 10 packs.",
            )
        expected_price = line.qty_packs * product["price_inr"]
        if not isclose(line.price_inr, expected_price, rel_tol=0, abs_tol=0.01):
            raise GuardrailBlock(
                "PRICE_CHANGED",
                f"The catalog price for {line.item_id} changed; rebuild and re-evaluate the draft.",
            )


def place_order(ctx: ToolContext, draft_id: int) -> dict:
    order = _check_draft_access(draft_id, ctx)
    if order["status"] == "PLACED":
        return {
            "ok": True,
            "order_id": draft_id,
            "status": "PLACED",
            "shop_order_id": order["shop_order_id"],
            "total_inr": order["total_inr"],
            "already_placed": True,
        }
    if order["status"] not in {"DRAFT", "PENDING_APPROVAL", "APPROVED"}:
        raise GuardrailBlock(
            "ORDER_STATE",
            f"Order {draft_id} cannot be placed from status {order['status']}.",
        )

    approved = repo.has_approved_escalation(draft_id)
    if order["status"] in {"PENDING_APPROVAL", "APPROVED"} and not approved:
        raise GuardrailBlock(
            "APPROVAL_REQUIRED",
            "This order is awaiting an approval record for this exact draft.",
        )
    draft, decision, catalog = _evaluate(draft_id, ctx, approved=approved)
    _validate_catalog_lines(draft.lines, catalog)
    if decision.action != "auto":
        raise GuardrailBlock(decision.reason_code, decision.reason_text)

    try:
        shop_result = shop_mock.place(
            draft.lines,
            catalog,
            idempotency_key=str(draft_id),
        )
    except shop_mock.ShopOrderError as error:
        raise GuardrailBlock(error.reason_code, error.reason) from error

    shipment_error = None
    try:
        shipment = delhivery_mock.create_shipment(draft_id)
    except Exception as error:
        shipment = {"waybill": None, "status": None}
        shipment_error = str(error)
    placed = repo.record_order_placement(
        draft_id,
        shop_result["shop_order_id"],
        waybill=shipment["waybill"],
        shipment_status=shipment["status"],
        decision_reason=decision.reason_text,
    )
    result = {
        "ok": True,
        "order_id": draft_id,
        "status": "PLACED",
        "shop_order_id": placed["shop_order_id"],
        "waybill": placed["waybill"],
        "shipment_status": placed["shipment_status"],
        "total_inr": placed["total_inr"],
    }
    if shipment_error:
        result["shipment_error"] = shipment_error
    return result


_BUILD_REORDER_PARAMS = {
    "type": "object",
    "properties": {
        "horizon_days": {
            "type": "integer",
            "minimum": 3,
            "maximum": 14,
            "default": 7,
            "description": "How many days of stock the reorder should cover.",
        },
    },
    "additionalProperties": False,
}
_DRAFT_ID_PARAMS = {
    "type": "object",
    "properties": {
        "draft_id": {"type": "integer", "description": "Draft id returned by build_reorder."},
    },
    "required": ["draft_id"],
    "additionalProperties": False,
}
_SEARCH_CATALOG_PARAMS = {
    "type": "object",
    "properties": {"query": {"type": "string", "minLength": 1}},
    "required": ["query"],
    "additionalProperties": False,
}
_FIND_SUBSTITUTE_PARAMS = {
    "type": "object",
    "properties": {"item_id": {"type": "string"}},
    "required": ["item_id"],
    "additionalProperties": False,
}
_CHECK_PINCODE_PARAMS = {
    "type": "object",
    "properties": {},
    "additionalProperties": False,
}
_ADJUST_ORDER_PARAMS = {
    "type": "object",
    "properties": {
        "draft_id": {"type": "integer"},
        "remove_item_ids": {"type": "array", "items": {"type": "string"}},
        "set_qty": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "item_id": {"type": "string"},
                    "qty_packs": {"type": "integer", "minimum": 1, "maximum": 10},
                },
                "required": ["item_id", "qty_packs"],
                "additionalProperties": False,
            },
        },
        "add": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "item_id": {"type": "string"},
                    "qty_packs": {"type": "integer", "minimum": 1, "maximum": 10},
                },
                "required": ["item_id", "qty_packs"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["draft_id"],
    "additionalProperties": False,
}

TOOLS: list[ToolSpec] = [
    ToolSpec(
        name="check_pincode",
        description="Check whether today's delivery service can serve the household's pincode. This is read-only and does not guarantee rider availability.",
        parameters=_CHECK_PINCODE_PARAMS,
        fn=check_pincode,
        kind="read",
        agents=("ops",),
        owner="P4",
    ),
    ToolSpec(
        name="search_catalog",
        description="Search the canonical grocery catalog by item id, English/Hindi name, or known alias. Returns at most five matching products and their current mock availability; it cannot place an order.",
        parameters=_SEARCH_CATALOG_PARAMS,
        fn=search_catalog,
        kind="read",
        agents=("ops",),
        owner="P4",
    ),
    ToolSpec(
        name="find_substitute",
        description="Find configured substitutes for a canonical item. Only returns in-stock items allowed by today's household rules; an empty list means no safe configured alternative.",
        parameters=_FIND_SUBSTITUTE_PARAMS,
        fn=find_substitute,
        kind="read",
        agents=("ops",),
        owner="P4",
    ),
    ToolSpec(
        name="build_reorder",
        description="Create a draft from low-stock pantry items and catalog pack sizes. This does not place or authorize an order; inspect skipped items and evaluate the draft next.",
        parameters=_BUILD_REORDER_PARAMS,
        fn=build_reorder,
        kind="act",
        agents=("ops",),
        owner="P4",
    ),
    ToolSpec(
        name="adjust_order",
        description="Edit only a DRAFT order owned by this Ops run. Adds canonical catalog items only, validates food rules and pack limits, and refreshes prices. Re-evaluate the changed draft before asking approval or placing it.",
        parameters=_ADJUST_ORDER_PARAMS,
        fn=adjust_order,
        kind="act",
        agents=("ops",),
        owner="P4",
    ),
    ToolSpec(
        name="evaluate_order",
        description="Check a draft against stock, pincode, authorized hold, weekly budget, family auto limit, and pantry confidence. This is read-only; it never places the order.",
        parameters=_DRAFT_ID_PARAMS,
        fn=evaluate_order,
        kind="read",
        agents=("ops",),
        owner="P4",
    ),
    ToolSpec(
        name="place_order",
        description="Place a draft with the shop only when a fresh guardrail check permits it, or the exact draft has family approval for an OVER_LIMIT/LOW_CONFIDENCE decision. Never retries a blocked draft unchanged; stock, pincode, hold, and weekly-budget failures cannot be approved around.",
        parameters=_DRAFT_ID_PARAMS,
        fn=place_order,
        kind="gated",
        agents=("ops",),
        owner="P4",
    ),
]
