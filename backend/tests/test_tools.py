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
from app.tools.notify_tools import request_family_approval
from app.tools.order_tools import place_order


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
    with TestClient(app) as client:
        unavailable = client.post(f"/api/escalations/{escalation_id}/approve")
    assert unavailable.status_code == 503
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
