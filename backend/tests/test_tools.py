"""P4 tool output and ordering guardrail tests.

Owner: P4. Edit only if you are P4 (PRD Section 7.2).
"""
import pytest
from fastapi.testclient import TestClient
from sqlmodel import create_engine

from app import db as database_module
from app.contracts import GuardrailBlock, OrderLine, ToolContext
from app.main import app
from app.db import repo
from app.db.seed import reset_all
from app.tools.household_tools import get_household, get_pantry_status
from app.tools.notify_tools import notify_family, request_family_approval
from app.tools.order_tools import adjust_order, find_substitute, place_order, search_catalog


@pytest.fixture
def isolated_database(tmp_path, monkeypatch):
    engine = create_engine(
        f"sqlite:///{(tmp_path / 'swaad-tools-test.db').as_posix()}",
        connect_args={"check_same_thread": False},
    )
    monkeypatch.setattr(database_module.session, "engine", engine)
    reset_all()
    yield
    engine.dispose()


def _ctx() -> ToolContext:
    return ToolContext(
        run_id=42,
        root_run_id=42,
        agent="ops",
        household_id=1,
        today="2026-12-15",
    )


def _draft(lines: list[OrderLine]):
    return repo.create_draft(lines, [], run_id=42)


def test_household_tools_return_limited_context_and_sorted_low_stock(isolated_database):
    household = get_household(_ctx())
    pantry = get_pantry_status(_ctx(), only_low=True)["items"]

    assert household["today"] == "2026-12-15"
    assert household["weekday"] == 1
    assert "cook_phone" not in household
    assert any("No non-veg on Tuesday" in rule for member in household["members"] for rule in member["rules"])
    assert all(item["days_left"] < 4 or item["confidence"] < 0.6 for item in pantry)
    assert pantry == sorted(pantry, key=lambda item: (item["days_left"], item["item_id"]))


def test_order_requires_approval_and_places_once(isolated_database):
    lines = [
        OrderLine(item_id="atta", sku="ATTA-5KG", name_en="Wheat flour",
                  qty_packs=1, price_inr=260, priority="essential"),
        OrderLine(item_id="toor_dal", sku="TOOR-1KG", name_en="Toor dal",
                  qty_packs=1, price_inr=160, priority="essential"),
        OrderLine(item_id="oil", sku="OIL-1L", name_en="Cooking oil",
                  qty_packs=1, price_inr=180, priority="essential"),
        OrderLine(item_id="chicken", sku="CHICKEN-1KG", name_en="Chicken",
                  qty_packs=1, price_inr=260, priority="optional"),
    ]
    draft = _draft(lines)
    with pytest.raises(GuardrailBlock) as blocked:
        place_order(_ctx(), draft.draft_id)
    assert blocked.value.code == "OVER_LIMIT"
    assert repo.get_hold()["spent_inr"] == 0
    assert repo.get_order(draft.draft_id)["status"] == "DRAFT"

    approval = request_family_approval(
        _ctx(), draft.draft_id, "Approve the ₹860 order for essential groceries."
    )
    assert approval["status"] == "PENDING_APPROVAL"
    repo.resolve_escalation(approval["escalation_id"], "APPROVED", "Approved")

    placed = place_order(_ctx(), draft.draft_id)
    repeated = place_order(_ctx(), draft.draft_id)
    assert placed["status"] == "PLACED"
    assert placed["shop_order_id"] == f"SHOP-{draft.draft_id}"
    assert repeated["already_placed"] is True
    assert repo.get_hold()["spent_inr"] == 860


def test_approval_cannot_override_out_of_stock(isolated_database):
    repo.set_demo_flags(out_of_stock=["chicken"])
    draft = _draft([
        OrderLine(item_id="chicken", sku="CHICKEN-1KG", name_en="Chicken",
                  qty_packs=1, price_inr=260, priority="optional"),
    ])

    with pytest.raises(GuardrailBlock) as blocked:
        request_family_approval(_ctx(), draft.draft_id, "Please approve chicken.")

    assert blocked.value.code == "OUT_OF_STOCK"
    assert repo.get_open_escalation() is None


def test_catalog_search_and_substitutes_apply_stock_and_weekday_rules(isolated_database):
    results = search_catalog(_ctx(), "wheat")
    assert results["results"][0]["item_id"] == "atta"

    substitutes = find_substitute(_ctx(), "paneer")["substitutes"]
    assert [entry["item_id"] for entry in substitutes] == ["chana"]

    repo.set_demo_flags(out_of_stock=["chana"])
    assert find_substitute(_ctx(), "paneer")["substitutes"] == []


def test_adjust_order_reprices_canonical_items_and_rejects_bad_additions(isolated_database):
    draft = _draft([
        OrderLine(item_id="atta", sku="ATTA-5KG", name_en="Wheat flour",
                  qty_packs=1, price_inr=260, priority="essential"),
    ])
    price = repo.get_catalog()["atta"]["price_inr"]
    changed = adjust_order(_ctx(), draft.draft_id, set_qty=[
        {"item_id": "atta", "qty_packs": 2},
    ])
    assert changed["total_inr"] == price * 2
    assert changed["lines"][0]["price_inr"] == price * 2

    with pytest.raises(ValueError, match="non-catalog item"):
        adjust_order(_ctx(), draft.draft_id, add=[
            {"item_id": "unknown", "qty_packs": 1},
        ])


def test_family_notifications_are_limited_per_run(isolated_database):
    for index in range(3):
        result = notify_family(_ctx(), f"Update {index}", "info")
        assert result["ok"] is True

    with pytest.raises(GuardrailBlock) as blocked:
        notify_family(_ctx(), "One too many", "warning")

    assert blocked.value.code == "NOTIFY_LIMIT"
    assert repo.count_notifications_for_run(42) == 3


def test_p4_read_and_mock_shop_routes(isolated_database):
    with TestClient(app) as client:
        today = client.get("/api/households/1/today")
        pantry = client.get("/api/households/1/pantry")
        hold = client.get("/api/payments/hold")
        catalog = client.get("/mock/shop/catalog")
        order = client.post(
            "/mock/shop/orders",
            headers={"Idempotency-Key": "route-test-1"},
            json={"lines": [{"item_id": "atta", "sku": "ATTA-5KG", "qty_packs": 1}]},
        )

        repo.set_demo_flags(out_of_stock=["toor_dal"])
        out_of_stock = client.post(
            "/mock/shop/orders",
            json={"lines": [{"item_id": "toor_dal", "sku": "TOOR-1KG", "qty_packs": 1}]},
        )

    assert today.status_code == 200 and today.json()["budget"]["status"] == "AUTHORIZED"
    assert pantry.status_code == 200 and len(pantry.json()) == 21
    assert hold.status_code == 200 and hold.json()["remaining_inr"] == 2000
    assert len(catalog.json()["items"]) == 21
    assert order.status_code == 200
    assert order.json() == {"shop_order_id": "SHOP-route-test-1", "status": "CONFIRMED"}
    assert out_of_stock.status_code == 400
    assert out_of_stock.json()["detail"]["reason_code"] == "OUT_OF_STOCK"


def test_p4_settings_flags_and_pantry_routes(isolated_database):
    with TestClient(app) as client:
        settings_response = client.get("/api/households/1/settings")
        settings_data = settings_response.json()
        settings_data["household"]["auto_limit_inr"] = 900
        updated_settings = client.put("/api/households/1/settings", json=settings_data)
        pantry = client.patch(
            "/api/households/1/pantry/atta",
            json={"qty": 2.5, "daily_use": 0.4},
        )
        flags = client.post(
            "/api/demo/flags",
            json={"today": "2026-12-15", "pincode_ok": False},
        )
        pincode = client.get("/mock/delhivery/pincode/632014")

    assert settings_response.status_code == 200
    assert updated_settings.status_code == 200, updated_settings.text
    assert updated_settings.json()["household"]["auto_limit_inr"] == 900
    assert pantry.status_code == 200
    assert pantry.json()["qty"] == 2.5
    assert pantry.json()["daily_use"] == 0.4
    assert flags.json()["today"] == "2026-12-15"
    assert pincode.json() == {"pincode": "632014", "serviceable": False}


def test_delivery_is_idempotent_and_updates_pantry(isolated_database):
    draft = _draft([
        OrderLine(item_id="atta", sku="ATTA-5KG", name_en="Wheat flour",
                  qty_packs=1, price_inr=260, priority="essential"),
    ])
    repo.advance_pantry()
    before = {item.item_id: item for item in repo.get_pantry()}["atta"].qty
    repo.record_order_placement(draft.draft_id, "SHOP-delivery-test")

    with TestClient(app) as client:
        shipment = client.post(
            "/mock/delhivery/shipments",
            json={"order_id": draft.draft_id},
        )
        delivered = client.post(f"/api/orders/{draft.draft_id}/deliver")
        repeated = client.post(f"/api/orders/{draft.draft_id}/deliver")
        orders = client.get("/api/households/1/orders")

    assert shipment.status_code == 200
    assert shipment.json()["waybill"] == f"DL{draft.draft_id}"
    assert delivered.status_code == 200
    assert delivered.json()["status"] == "DELIVERED"
    assert repeated.status_code == 200
    assert {item.item_id: item for item in repo.get_pantry()}["atta"].qty == before + 5
    assert orders.json()[0]["id"] == draft.draft_id


def test_payment_hold_and_close_week_mock_routes(isolated_database):
    current = repo.get_latest_hold_record()
    repo.set_payment_hold_status(current["id"], "CAPTURED")

    with TestClient(app) as client:
        created = client.post("/api/payments/hold", json={"amount_inr": 1500})
        duplicate = client.post("/api/payments/hold", json={"amount_inr": 1000})
        closed = client.post("/api/payments/close-week")

    assert created.status_code == 200
    assert created.json()["status"] == "AUTHORIZED"
    assert created.json()["checkout_url"] == "mock://authorized"
    assert duplicate.status_code == 409
    assert closed.status_code == 200
    assert closed.json() == {"captured_inr": 0, "released_inr": 1500}


def test_rule_proposal_requires_family_decision(isolated_database):
    proposal_id = repo.create_rule_proposal(
        run_id=42,
        member_name="Nani",
        type="exclude_ingredient",
        value="paneer",
        weekday=None,
        reason="Family requested no paneer.",
    )
    with TestClient(app) as client:
        listed = client.get("/api/households/1/rule-proposals")
        accepted = client.post(f"/api/rule-proposals/{proposal_id}/accept")
        duplicate = client.post(f"/api/rule-proposals/{proposal_id}/reject")

    assert listed.status_code == 200
    assert listed.json()[0]["status"] == "PENDING"
    assert accepted.status_code == 200
    assert accepted.json()["status"] == "ACCEPTED"
    assert duplicate.status_code == 409
    assert any(
        rule["member_id"] == 3 and rule["value"] == "paneer"
        for rule in repo.get_rules()
    )


def test_approval_route_resolves_order_and_resumes_ops(isolated_database, monkeypatch):
    from app.agent import ops_agent

    draft = _draft([
        OrderLine(item_id="atta", sku="ATTA-5KG", name_en="Wheat flour",
                  qty_packs=1, price_inr=260, priority="essential"),
    ])
    escalation_id = repo.create_escalation(
        "APPROVE_ORDER", "Please approve", 42, draft.draft_id,
    )
    replies = []
    assert repo.get_escalation(escalation_id)["status"] == "OPEN"

    monkeypatch.setattr(
        ops_agent,
        "on_family_reply",
        lambda escalation_id, approved, comment: replies.append(
            (escalation_id, approved, comment)
        ),
        raising=False,
    )

    with TestClient(app) as client:
        response = client.post(
            f"/api/escalations/{escalation_id}/approve",
            json={"comment": "Approved"},
        )

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert replies == [(escalation_id, True, "Approved")]
    assert repo.get_order(draft.draft_id)["status"] == "APPROVED"
