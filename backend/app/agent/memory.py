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


RULE_TYPES = ("exclude_tag", "exclude_ingredient", "weekday_exclude_tag")


def _known_values() -> tuple[set[str], set[str]]:
    """(known dish tags, known item ids) from P4's data. Empty sets when repo isn't available."""
    tags, items = set(), set()
    try:
        from app.db import repo
        for d in repo.get_dishes():
            tags.update(getattr(d, "tags", []) or [])
        items.update(repo.get_items_meta().keys())
    except Exception:
        pass
    return tags, items


def _propose_rule(ctx: ToolContext, type: str, value: str, reason: str,
                  member_name: str | None = None, weekday: int | None = None) -> dict:
    if type not in RULE_TYPES:
        return {"ok": False, "error": f"type must be one of {', '.join(RULE_TYPES)}"}
    if type == "weekday_exclude_tag" and (weekday is None or not 0 <= int(weekday) <= 6):
        return {"ok": False, "error": "weekday_exclude_tag needs weekday 0 (Monday) to 6 (Sunday)"}
    tags, items = _known_values()
    known = items if type == "exclude_ingredient" else tags
    if known and value not in known:
        return {"ok": False, "error": f"unknown value {value!r}; use one of: {', '.join(sorted(known)[:30])}"}
    try:
        from app.db import repo
        pid = repo.create_rule_proposal(ctx.root_run_id, member_name, type, value,
                                        int(weekday) if weekday is not None else None, reason)
    except (ImportError, AttributeError):
        return {"ok": False, "error": "rule proposals are not available yet"}
    return {"ok": True, "proposal_id": pid, "status": "PENDING"}   # never activated here: the family decides


PROPOSE_RULE_PARAMS = {
    "type": "object",
    "properties": {
        "type": {"type": "string", "enum": list(RULE_TYPES)},
        "value": {"type": "string", "description": "A known dish tag (e.g. added_sugar) or item id (e.g. paneer)."},
        "reason": {"type": "string", "maxLength": 200,
                   "description": "What the family or cook said that suggests this rule."},
        "member_name": {"type": "string", "description": "Who the rule is for. Omit for the whole household."},
        "weekday": {"type": "integer", "minimum": 0, "maximum": 6,
                    "description": "Only for weekday_exclude_tag. Monday = 0."},
    },
    "required": ["type", "value", "reason"],
}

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
        name="propose_rule",
        description=("Suggest a lasting rule when the family or cook said something that sounds permanent "
                     "(e.g. 'no paneer this week', 'Nani cannot have fried food'). It only creates a PENDING "
                     "proposal; the family accepts or rejects it, and it never changes today's decisions. "
                     "Do not use it for one-off requests."),
        parameters=PROPOSE_RULE_PARAMS, fn=_propose_rule, kind="act", agents=("ops",), owner="P2",
    ),
    ToolSpec(
        name="finish",
        description=("Ends this morning's run. Call it last, once the menu is chosen and the order is placed, "
                     "rejected or not needed. Cannot be used while a family approval is still pending."),
        parameters=FINISH_PARAMS, fn=_finish, kind="terminal", agents=("ops",), owner="P2",
    ),
]
