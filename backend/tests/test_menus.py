"""Menu filtering and ranking tests.

Owner: P4. Edit only if you are P4 (PRD Section 7.2).
"""
from app.brain.menus import plan_menus
from app.brain.rules import violations
from app.contracts import Dish, PantryItem


def dish(dish_id: str, course: str, ingredients=None, tags=None) -> Dish:
    return Dish(
        id=dish_id,
        name_en=dish_id,
        name_hi=dish_id,
        course=course,
        ingredients=ingredients or {},
        tags=tags or ["veg"],
    )


def pantry_item(item_id: str, qty: float = 10) -> PantryItem:
    return PantryItem(
        item_id=item_id, name_en=item_id, name_hi=item_id, qty=qty,
        unit="kg", daily_use=1, confidence=1, last_confirmed="2026-12-09",
        days_left=qty,
    )


def test_plan_menus_returns_safe_distinct_mains_and_reasons():
    dishes = [
        dish("rajma", "main", {"rajma": 0.1}, ["veg", "protein"]),
        dish("chole", "main", {"chana": 0.1}),
        dish("kheer", "side", {"sugar": 0.1}, ["veg", "added_sugar"]),
        dish("raita", "side", {"curd": 0.1}),
        dish("roti", "staple", {"atta": 0.1}),
    ]
    menus = plan_menus(
        household={},
        members=[{"id": 1, "name": "Nani", "likes": ["rajma"], "dislikes": []}],
        rules=[{"member_id": 1, "type": "exclude_tag", "value": "added_sugar"}],
        pantry=[pantry_item(item) for item in ("rajma", "chana", "curd", "atta", "sugar")],
        dishes=dishes,
        history=[],
        date="2026-12-09",
    )

    assert len(menus) == 2
    assert len({menu.main.id for menu in menus}) == len(menus)
    assert all(menu.side.id == "raita" for menu in menus)
    assert all(not violations(menu, [{"id": 1}], [
        {"member_id": 1, "type": "exclude_tag", "value": "added_sugar"}
    ], "2026-12-09") for menu in menus)
    assert menus[0].main.id == "rajma"
    assert any("Nani likes rajma" in reason for reason in menus[0].why)
