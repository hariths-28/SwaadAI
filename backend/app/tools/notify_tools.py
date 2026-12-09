"""Family approval tools for the Ops agent (PRD 10.1).

Owner: P4. Edit only if you are P4 (PRD Section 7.2).
"""
from __future__ import annotations

from app.brain.decide import decide
from app.contracts import GuardrailBlock, ToolContext, ToolSpec
from app.db import repo


def request_family_approval(ctx: ToolContext, draft_id: int, message: str) -> dict:
    if not message.strip() or len(message) > 400:
        raise ValueError("Approval message must contain 1–400 characters.")
    order = repo.get_order(draft_id)
    if order["household_id"] != ctx.household_id or order["run_id"] != ctx.root_run_id:
        raise GuardrailBlock(
            "DRAFT_ACCESS",
            "This approval request must refer to a draft created by the current Ops run.",
        )
    if order["status"] != "DRAFT":
        raise GuardrailBlock(
            "ORDER_STATE",
            f"Only a DRAFT order can be submitted for approval (current status: {order['status']}).",
        )
    if repo.get_open_escalation(ctx.household_id):
        raise GuardrailBlock(
            "APPROVAL_ALREADY_PENDING",
            "Resolve the household's existing approval request before creating another.",
        )

    draft = repo.get_draft(draft_id)
    household = repo.get_household(ctx.household_id)
    pantry = repo.get_pantry(ctx.household_id)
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
    )
    if decision.reason_code not in {"OVER_LIMIT", "LOW_CONFIDENCE"}:
        raise GuardrailBlock(
            decision.reason_code,
            "Family approval is only for an over-limit or low-confidence draft; fix other blockers first.",
        )

    escalation_id = repo.create_escalation(
        kind="APPROVE_ORDER",
        message=message.strip(),
        run_id=ctx.root_run_id,
        order_id=draft_id,
        hid=ctx.household_id,
    )
    repo.set_order_status(
        draft_id,
        "PENDING_APPROVAL",
        decision_reason=decision.reason_code,
    )
    return {
        "ok": True,
        "escalation_id": escalation_id,
        "draft_id": draft_id,
        "status": "PENDING_APPROVAL",
        "total_inr": draft.total_inr,
        "waiting_for": "family",
    }


_REQUEST_APPROVAL_PARAMS = {
    "type": "object",
    "properties": {
        "draft_id": {"type": "integer"},
        "message": {
            "type": "string",
            "minLength": 1,
            "maxLength": 400,
            "description": "Explain the items, total, and why family approval is needed.",
        },
    },
    "required": ["draft_id", "message"],
    "additionalProperties": False,
}

TOOLS: list[ToolSpec] = [
    ToolSpec(
        name="request_family_approval",
        description="Pause this Ops run and ask the family to approve the exact draft when its only blocker is OVER_LIMIT or LOW_CONFIDENCE. Cannot override out-of-stock, pincode, missing/unauthorized hold, or weekly-budget failures.",
        parameters=_REQUEST_APPROVAL_PARAMS,
        fn=request_family_approval,
        kind="wait",
        agents=("ops",),
        owner="P4",
        wait_for="family",
    ),
]
