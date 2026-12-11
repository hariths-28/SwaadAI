"""Reorder calculation and guardrail tests.

Owner: P4. Edit only if you are P4 (PRD Section 7.2).
"""
from app.brain.decide import build_reorder, decide
from app.contracts import OrderLine, PantryItem


def pantry_item(item_id, qty, daily_use, confidence=0.9):
    return PantryItem(
        item_id=item_id, name_en=item_id, name_hi=item_id, qty=qty,
        unit="kg", daily_use=daily_use, confidence=confidence,
        last_confirmed="2026-12-09",
        days_left=qty / daily_use if daily_use else 99,
    )


def line(item_id, price):
    return OrderLine(
        item_id=item_id, sku=f"{item_id}-sku", name_en=item_id,
        qty_packs=1, price_inr=price,
    )


def test_build_reorder_default_demo_is_420_rupees():
    catalog = {
        "atta": {"sku": "ATTA-5KG", "pack_size": 5, "price_inr": 260},
        "toor_dal": {"sku": "TOOR-1KG", "pack_size": 1, "price_inr": 160},
    }

    lines, skipped = build_reorder(
        [pantry_item("atta", 1, 0.5), pantry_item("toor_dal", 0.15, 0.1)],
        catalog,
    )

    assert {item.item_id for item in lines} == {"atta", "toor_dal"}
    assert sum(item.price_inr for item in lines) == 420
    assert all(item.qty_packs == 1 for item in lines)
    assert skipped == []


def test_decide_allows_420_and_blocks_unapproved_1080_then_approved():
    catalog = {
        item: {"in_stock": True}
        for item in ("atta", "toor_dal", "oil", "rice")
    }
    hold = {"status": "AUTHORIZED", "amount_inr": 2000, "spent_inr": 0}
    household = {"auto_limit_inr": 800}
    pantry = [
        pantry_item("atta", 1, 0.5),
        pantry_item("toor_dal", 0.15, 0.1),
        pantry_item("oil", 0.05, 0.1),
        pantry_item("rice", 0.1, 0.3),
    ]

    happy = decide(
        [line("atta", 260), line("toor_dal", 160)],
        pantry, household, hold, True, catalog,
    )
    over_limit = [line("atta", 260), line("toor_dal", 160), line("oil", 180), line("rice", 480)]
    blocked = decide(over_limit, pantry, household, hold, True, catalog)
    approved = decide(over_limit, pantry, household, hold, True, catalog, approved=True)

    assert happy.action == "auto" and happy.total_inr == 420
    assert blocked.action == "ask_family" and blocked.reason_code == "OVER_LIMIT"
    assert approved.action == "auto" and approved.total_inr == 1080


def test_decide_refuses_out_of_stock_before_budget_checks():
    result = decide(
        [line("atta", 260)],
        [pantry_item("atta", 1, 0.5)],
        {"auto_limit_inr": 800},
        {"status": "AUTHORIZED", "amount_inr": 2000, "spent_inr": 0},
        True,
        {"atta": {"in_stock": False}},
    )
    assert result.reason_code == "OUT_OF_STOCK"


def test_decision_reasons_are_sentences_the_family_can_read():
    # The Orders and Today screens print decision_reason after "Because:". It used to show "OK".
    pantry = [pantry_item("atta", 0.5, 0.5), pantry_item("toor_dal", 0.1, 0.1)]
    household = {"auto_limit_inr": 800}
    hold = {"status": "AUTHORIZED", "amount_inr": 2000, "spent_inr": 0}
    catalog = {"atta": {"in_stock": True}, "toor_dal": {"in_stock": True}}
    small = decide([line("atta", 260), line("toor_dal", 160)], pantry, household, hold, True, catalog)
    assert small.reason_text == "₹420 is within the auto-order limit and this week's budget."
    big = [line("atta", 600), line("toor_dal", 300)]
    over = decide(big, pantry, household, hold, True, catalog)
    assert (over.reason_code, over.reason_text) == ("OVER_LIMIT", "₹900 is over the ₹800 auto-order limit.")
    approved = decide(big, pantry, household, hold, True, catalog, approved=True)
    assert approved.reason_text == "₹900 is over the auto-order limit, and the family approved it."
