"""Pantry estimate and cook-question tests.

Owner: P4. Edit only if you are P4 (PRD Section 7.2).
"""
from app.brain.pantry import add_delivery, apply_reports, daily_decay, pick_questions
from app.contracts import Dish, OrderLine, PantryItem, StockReport


def pantry_item(item_id="atta", qty=1, daily_use=0.5, confidence=0.8):
    return PantryItem(
        item_id=item_id, name_en=item_id, name_hi=item_id, qty=qty,
        unit="kg", daily_use=daily_use, confidence=confidence,
        last_confirmed="2026-12-08",
        days_left=qty / daily_use if daily_use else 99,
    )


def test_apply_reports_updates_quantity_confidence_and_date():
    original = pantry_item()
    result = apply_reports(
        [original],
        [StockReport(item_id="atta", qty=500, unit="g", confidence=0.9, raw_text="half kg")],
        "2026-12-09",
    )[0]

    assert result.qty == 0.5
    assert result.days_left == 1
    assert result.confidence == 0.9
    assert result.last_confirmed == "2026-12-09"
    assert original.qty == 1


def test_decay_questions_and_delivery_update_estimates():
    items = [
        pantry_item("atta", qty=1, daily_use=0.5, confidence=0.5),
        pantry_item("rice", qty=1.5, daily_use=0.5, confidence=0.4),
    ]
    decayed = daily_decay(items, days=2)
    candidates = [
        Dish(id="roti", name_en="Roti", name_hi="रोटी", course="staple",
             ingredients={"atta": 0.1}, tags=["veg"]),
        Dish(id="rice", name_en="Rice", name_hi="चावल", course="staple",
             ingredients={"rice": 0.1}, tags=["veg"]),
    ]

    assert decayed[0].qty == 0
    assert round(decayed[0].confidence, 3) == round(0.5 * 0.85 ** 2, 3)
    assert pick_questions(decayed, candidates, exclude=["atta"]) == ["rice"]

    delivered = add_delivery(
        [items[0]],
        [OrderLine(item_id="atta", sku="ATTA-5KG", name_en="Atta", qty_packs=1, price_inr=260)],
        {"atta": {"pack_size": 5}},
        today="2026-12-09",
    )[0]
    assert delivered.qty == 6
    assert delivered.confidence == 0.95
    assert delivered.last_confirmed == "2026-12-09"
