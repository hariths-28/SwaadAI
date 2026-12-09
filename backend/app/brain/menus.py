"""Deterministic menu filtering and scoring (PRD Sections 9.2 and 13.3).

Owner: P4. Edit only if you are P4 (PRD Section 7.2).
"""
from __future__ import annotations

from datetime import date as calendar_date

from app.contracts import Dish, Menu, PantryItem
from app.brain.rules import allowed_dishes, violations


def _recent_dishes(history: list[dict], today: str) -> set[str]:
    today_date = calendar_date.fromisoformat(today)
    recent = set()
    for entry in history:
        entry_date = entry.get("date")
        if entry_date:
            try:
                age = (today_date - calendar_date.fromisoformat(entry_date)).days
            except ValueError:
                continue
            if age < 0 or age > 3:
                continue
        recent.update(value for value in (entry.get("main_id"), entry.get("side_id")) if value)
    return recent


def _ingredients(dishes: tuple[Dish, ...], servings: int) -> dict[str, float]:
    needed: dict[str, float] = {}
    for dish in dishes:
        for item_id, amount in dish.ingredients.items():
            needed[item_id] = needed.get(item_id, 0) + amount * servings
    return needed


def plan_menus(
    household: dict,
    members: list[dict],
    rules: list[dict],
    pantry: list[PantryItem],
    dishes: list[Dish],
    history: list[dict],
    date: str,
    n: int = 3,
) -> list[Menu]:
    """Return up to ``n`` safe menus with distinct mains, ranked by fit."""
    if n <= 0:
        return []
    safe = allowed_dishes(dishes, members, rules, date)
    mains = [dish for dish in safe if dish.course == "main"]
    sides = [dish for dish in safe if dish.course == "side"]
    staples = [dish for dish in safe if dish.course == "staple"]
    if not mains or not sides or not staples:
        return []

    pantry_qty = {item.item_id: item.qty for item in pantry}
    recent = _recent_dishes(history, date)
    servings = max(1, len(members))
    scored: list[tuple[float, Dish, Dish, Dish, list[str], list[str]]] = []

    for main in mains:
        for side in sides:
            for staple in staples:
                courses = (main, side, staple)
                required = _ingredients(courses, servings)
                stock_fraction = (
                    sum(pantry_qty.get(item_id, 0) >= qty for item_id, qty in required.items())
                    / len(required)
                    if required else 1.0
                )
                repeated = sum(dish.id in recent for dish in (main, side))
                likes = 0
                liked_by: list[str] = []
                for member in members:
                    liked = set(member.get("likes") or [])
                    disliked = set(member.get("dislikes") or [])
                    for dish in (main, side):
                        if dish.id in liked:
                            likes += 1
                            liked_by.append(f"{member.get('name', 'A family member')} likes {dish.name_en}")
                        if dish.id in disliked:
                            likes -= 1
                protein = any("protein" in dish.tags for dish in (main, side))
                score = 3 * stock_fraction - 2 * repeated + likes + int(protein)

                why = []
                why.append("all ingredients in stock" if stock_fraction == 1 else "some ingredients may need shopping")
                why.append("not cooked in the last 3 days" if not repeated else "includes a recently cooked dish")
                if liked_by:
                    why.append(liked_by[0])
                if protein:
                    why.append("good source of protein")
                used = sorted(required)
                scored.append((score, main, side, staple, why, used))

    scored.sort(key=lambda result: (
        -result[0], result[1].id, result[2].id, result[3].id
    ))
    selected = []
    selected_mains = set()
    for score, main, side, staple, why, used in scored:
        if main.id in selected_mains:
            continue
        menu = Menu(
            index=len(selected) + 1,
            main=main,
            side=side,
            staple=staple,
            score=score,
            why=why,
            uses_items=used,
        )
        if violations(menu, members, rules, date):
            continue
        selected.append(menu)
        selected_mains.add(main.id)
        if len(selected) >= n:
            break
    return selected
