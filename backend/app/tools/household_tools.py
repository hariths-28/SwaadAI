"""Read-only household tools for the Ops agent (PRD 10.1).

Owner: P4. Edit only if you are P4 (PRD Section 7.2).
"""
from __future__ import annotations

from datetime import date

from app.contracts import ToolContext, ToolSpec
from app.db import repo


def _today(ctx: ToolContext) -> str:
    flags = repo.get_demo_flags()
    return ctx.today or flags["today"] or date.today().isoformat()


def get_household(ctx: ToolContext) -> dict:
    household = repo.get_household(ctx.household_id)
    members = repo.get_members(ctx.household_id)
    rules = repo.get_rules(ctx.household_id)
    today = _today(ctx)
    weekday = date.fromisoformat(today).weekday()

    member_summaries = []
    for member in members:
        applicable_rules = [
            rule.get("note") or f"{rule['type']}: {rule['value']}"
            for rule in rules
            if rule.get("member_id") in (None, member["id"])
            and (
                rule["type"] != "weekday_exclude_tag"
                or rule.get("weekday") == weekday
            )
        ]
        member_summaries.append({
            "name": member["name"],
            "age": member["age"],
            "likes": member["likes"],
            "dislikes": member["dislikes"],
            "rules": applicable_rules,
        })

    return {
        "ok": True,
        "name": household["name"],
        "cook_name": household["cook_name"],
        "cook_salutation": household["cook_salutation"],
        "pincode": household["pincode"],
        "auto_limit_inr": household["auto_limit_inr"],
        "weekly_budget_inr": household["weekly_budget_inr"],
        "members": member_summaries,
        "today": today,
        "weekday": weekday,
    }


def get_pantry_status(ctx: ToolContext, only_low: bool = False) -> dict:
    items = repo.get_pantry_current(ctx.today, ctx.household_id)
    if only_low:
        items = [
            item for item in items
            if item.days_left < 4 or item.confidence < 0.6
        ]
    items.sort(key=lambda item: (item.days_left, item.item_id))
    return {"ok": True, "items": [item.model_dump() for item in items]}


def get_recent_menus(ctx: ToolContext, days: int = 3) -> dict:
    if not 1 <= days <= 14:
        raise ValueError("days must be between 1 and 14")
    dish_names = {dish.id: dish.name_en for dish in repo.get_dishes()}
    history = repo.get_history(days, ctx.household_id)
    return {
        "ok": True,
        "menus": [
            {
                "date": entry["date"],
                "main": dish_names.get(entry["main_id"], entry["main_id"]),
                "side": dish_names.get(entry["side_id"], entry["side_id"]),
                "staple": dish_names.get(entry["staple_id"], entry["staple_id"]),
            }
            for entry in history
        ],
    }


def get_budget_status(ctx: ToolContext) -> dict:
    household = repo.get_household(ctx.household_id)
    hold = repo.get_hold(ctx.household_id)
    return {
        "ok": True,
        "hold_status": hold["status"] if hold else None,
        "weekly_budget_inr": household["weekly_budget_inr"],
        "spent_inr": hold["spent_inr"] if hold else 0,
        "remaining_inr": hold["remaining_inr"] if hold else 0,
        "auto_limit_inr": household["auto_limit_inr"],
    }


_EMPTY_PARAMS = {"type": "object", "properties": {}, "additionalProperties": False}
_PANTRY_PARAMS = {
    "type": "object",
    "properties": {
        "only_low": {
            "type": "boolean",
            "description": "Return only items under four days of stock or below 0.6 confidence.",
        },
    },
    "additionalProperties": False,
}
_RECENT_MENUS_PARAMS = {
    "type": "object",
    "properties": {
        "days": {"type": "integer", "minimum": 1, "maximum": 14, "default": 3},
    },
    "additionalProperties": False,
}

TOOLS: list[ToolSpec] = [
    ToolSpec(
        name="get_household",
        description="Read the household's preferences, active food rules, budget limits, and today's date. Does not expose contact details or change data.",
        parameters=_EMPTY_PARAMS,
        fn=get_household,
        kind="read",
        agents=("ops",),
        owner="P4",
    ),
    ToolSpec(
        name="get_pantry_status",
        description="Read pantry quantities and confidence. Use only_low=true to focus on items that may run out soon or need confirmation. Does not change stock.",
        parameters=_PANTRY_PARAMS,
        fn=get_pantry_status,
        kind="read",
        agents=("ops",),
        owner="P4",
    ),
    ToolSpec(
        name="get_recent_menus",
        description="Read recent main/side/staple choices to avoid repetition. Days must be between 1 and 14; this tool does not plan or record a menu.",
        parameters=_RECENT_MENUS_PARAMS,
        fn=get_recent_menus,
        kind="read",
        agents=("ops",),
        owner="P4",
    ),
    ToolSpec(
        name="get_budget_status",
        description="Read the authorized payment hold, weekly spend remaining, and automatic-order limit. Does not authorize spending.",
        parameters=_EMPTY_PARAMS,
        fn=get_budget_status,
        kind="read",
        agents=("ops",),
        owner="P4",
    ),
]
