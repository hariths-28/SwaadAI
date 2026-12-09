"""Health rules as hard filters (PRD Sections 9.2 and 13.2). Pure.

Owner: P4. Edit only if you are P4 (PRD Section 7.2).
"""
from __future__ import annotations

from datetime import date as calendar_date

from app.contracts import Dish, Menu


def _applies(rule: dict, member: dict, weekday: int) -> bool:
    if not rule.get("active", True):
        return False
    member_id = rule.get("member_id")
    if member_id is not None and member_id != member.get("id"):
        return False
    if rule.get("type") == "weekday_exclude_tag":
        return rule.get("weekday") == weekday
    return True


def _dish_violations(dish: Dish, rules: list[dict], weekday: int) -> list[str]:
    problems = []
    tags = set(dish.tags)
    ingredients = set(dish.ingredients)
    for rule in rules:
        if not rule.get("active", True):
            continue
        rule_type = rule.get("type")
        value = rule.get("value")
        if rule_type == "weekday_exclude_tag" and rule.get("weekday") != weekday:
            continue
        if rule_type == "exclude_tag" and value in tags:
            problems.append(f"{dish.id} contains forbidden tag {value}")
        elif rule_type == "exclude_ingredient" and value in ingredients:
            problems.append(f"{dish.id} contains forbidden ingredient {value}")
        elif rule_type == "weekday_exclude_tag" and value in tags:
            problems.append(f"{dish.id} contains weekday-forbidden tag {value}")
    return problems


def _dish_violations_on_date(
    dish: Dish, rules: list[dict], date_text: str, weekday: int
) -> list[str]:
    problems = _dish_violations(dish, rules, weekday)
    for rule in rules:
        if not rule.get("active", True) or rule.get("type") != "fasting_dates":
            continue
        dates = rule.get("dates") or []
        if isinstance(dates, str):
            dates = [dates]
        if isinstance(dates, dict):
            dates = list(dates)
        if rule.get("value") and not dates:
            dates = [rule["value"]]
        if date_text in dates and "vrat_ok" not in dish.tags:
            problems.append(f"{dish.id} is not suitable for fasting on {date_text}")
    return problems


def _active_rules_for_member(
    rules: list[dict], member: dict, weekday: int
) -> list[dict]:
    return [rule for rule in rules if _applies(rule, member, weekday)]


def allowed_dishes(
    dishes: list[Dish], members: list[dict], rules: list[dict], date: str
) -> list[Dish]:
    """Keep dishes compatible with every member and all family-wide rules."""
    weekday = calendar_date.fromisoformat(date).weekday()
    allowed = []
    for dish in dishes:
        blocked = False
        for member in members or [{}]:
            member_rules = _active_rules_for_member(rules, member, weekday)
            if _dish_violations_on_date(dish, member_rules, date, weekday):
                blocked = True
                break
        if not blocked:
            allowed.append(dish)
    return allowed


def violations(menu: Menu, members: list[dict], rules: list[dict], date: str) -> list[str]:
    """Re-check all three courses of a completed menu against today's rules."""
    weekday = calendar_date.fromisoformat(date).weekday()
    problems = []
    for member in members or [{}]:
        member_rules = _active_rules_for_member(rules, member, weekday)
        for dish in (menu.main, menu.side, menu.staple):
            problems.extend(_dish_violations_on_date(dish, member_rules, date, weekday))
    return list(dict.fromkeys(problems))
