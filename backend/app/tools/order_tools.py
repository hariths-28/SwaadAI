"""Order-building and guarded placement tools for the Ops agent.

Owner: P4. Edit only if you are P4 (PRD Section 7.2).
"""
from __future__ import annotations

from math import isclose

from app.brain.decide import build_reorder as build_reorder_brain, decide
from app.contracts import GuardrailBlock, ToolContext, ToolSpec
from app.db import repo
from app.integrations import shop_mock


def build_reorder(ctx: ToolContext, horizon_days: int = 7) -> dict:
    if not 3 <= horizon_days <= 14:
        raise ValueError("horizon_days must be between 3 and 14")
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
    pantry = repo.get_pantry(ctx.household_id)
    household = repo.get_household(ctx.household_id)
    hold = repo.get_hold(ctx.household_id)
    flags = repo.get_demo_flags()
    catalog = repo.get_catalog()
    decision = decide(
        draft.lines,
        pantry,
        household,
        hold,
        flags["pincode_ok"],
        catalog,
        approved=approved,
    )
    return draft, decision, catalog


def evaluate_order(ctx: ToolContext, draft_id: int) -> dict:
    _, decision, _ = _evaluate(draft_id, ctx)
    return {"ok": True, **decision.model_dump()}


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

    placed = repo.record_order_placement(draft_id, shop_result["shop_order_id"])
    return {
        "ok": True,
        "order_id": draft_id,
        "status": "PLACED",
        "shop_order_id": placed["shop_order_id"],
        "total_inr": placed["total_inr"],
    }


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

TOOLS: list[ToolSpec] = [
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
