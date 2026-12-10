"""Health-rule tests for the deterministic brain.

Owner: P4. Edit only if you are P4 (PRD Section 7.2).
"""
from app.brain.rules import allowed_dishes, violations
from app.contracts import Dish, Menu


def dish(dish_id: str, course: str, tags: list[str], ingredients=None) -> Dish:
    return Dish(
        id=dish_id,
        name_en=dish_id,
        name_hi=dish_id,
        course=course,
        ingredients=ingredients or {},
        tags=tags,
    )


def test_family_rule_excludes_sugary_dessert_for_nani():
    kheer = dish("kheer", "side", ["veg", "added_sugar"])
    raita = dish("raita", "side", ["veg"])
    rules = [{"member_id": 3, "type": "exclude_tag", "value": "added_sugar"}]

    assert allowed_dishes([kheer, raita], [{"id": 3}], rules, "2026-12-09") == [raita]


def test_tuesday_excludes_non_veg_and_egg():
    dishes = [
        dish("chicken", "main", ["non_veg"]),
        dish("egg_curry", "main", ["egg"]),
        dish("rajma", "main", ["veg"]),
    ]
    rules = [
        {"member_id": None, "type": "weekday_exclude_tag", "value": "non_veg", "weekday": 1},
        {"member_id": None, "type": "weekday_exclude_tag", "value": "egg", "weekday": 1},
    ]

    assert [item.id for item in allowed_dishes(dishes, [], rules, "2026-12-15")] == ["rajma"]


def test_violations_rechecks_all_menu_courses_and_fasting_dates():
    main = dish("chicken", "main", ["non_veg"])
    side = dish("raita", "side", ["veg"])
    staple = dish("rice", "staple", ["veg"])
    menu = Menu(index=1, main=main, side=side, staple=staple, score=0, why=[], uses_items=[])

    errors = violations(
        menu, [],
        [{"type": "fasting_dates", "dates": ["2026-12-09"]}],
        "2026-12-09",
    )
    assert any("chicken" in error for error in errors)
    assert any("raita" in error for error in errors)
