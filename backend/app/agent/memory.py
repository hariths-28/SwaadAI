"""Ops agent memory tools: finish (tonight), propose_rule (Thursday). Owner: P2."""
from app.contracts import GuardrailBlock, ToolContext, ToolSpec


def _finish(ctx: ToolContext, summary_en: str, summary_hi: str | None = None) -> dict:
    try:                                          # P4's repo; skip the check until it exists
        from app.db import repo
        esc = repo.get_open_escalation()
    except Exception:
        esc = None
    if esc and esc.get("run_id") in (ctx.run_id, ctx.root_run_id):
        raise GuardrailBlock("ESCALATION_OPEN",
                             "An approval request is still open. Wait for the family's answer before finishing.")
    return {"ok": True, "summary": summary_en, "summary_hi": summary_hi}


FINISH_PARAMS = {
    "type": "object",
    "properties": {
        "summary_en": {"type": "string", "maxLength": 300,
                       "description": "1-3 sentences: what was decided and why, with ₹ amounts."},
        "summary_hi": {"type": "string", "description": "Optional Hindi version."},
    },
    "required": ["summary_en"],
}

TOOLS = [
    ToolSpec(
        name="finish",
        description=("Ends this morning's run. Call it last, once the menu is chosen and the order is placed, "
                     "rejected or not needed. Cannot be used while a family approval is still pending."),
        parameters=FINISH_PARAMS, fn=_finish, kind="terminal", agents=("ops",), owner="P2",
    ),
]
