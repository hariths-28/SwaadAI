"""Database seed and repository tests using an isolated temporary SQLite file.

Owner: P4. Edit only if you are P4 (PRD Section 7.2).
"""
import pytest
from sqlmodel import create_engine

from app import db as database_module
from app.contracts import OrderLine
from app.db import repo
from app.db.seed import reset_all


@pytest.fixture
def isolated_database(tmp_path, monkeypatch):
    engine = create_engine(
        f"sqlite:///{(tmp_path / 'swaad-test.db').as_posix()}",
        connect_args={"check_same_thread": False},
    )
    monkeypatch.setattr(database_module.session, "engine", engine)
    reset_all()
    yield
    engine.dispose()


def test_reset_all_applies_scenario_overrides(isolated_database):
    reset_all({
        "today": "2026-12-10",
        "pantry_overrides": {"atta": {"qty": 0.25, "confidence": 0.6}},
        "household_overrides": {"auto_limit_inr": 900},
        "flags": {"pincode_ok": False, "out_of_stock": ["rice"]},
        "hold": {"amount_inr": 1500, "spent_inr": 200},
    })

    assert repo.get_household()["auto_limit_inr"] == 900
    assert len(repo.get_members()) == 4
    pantry = {item.item_id: item for item in repo.get_pantry()}
    assert pantry["atta"].qty == 0.25
    assert pantry["atta"].days_left == 0.5
    assert repo.get_hold()["remaining_inr"] == 1300
    flags = repo.get_demo_flags()
    assert flags == {
        "pincode_ok": False,
        "out_of_stock": ["rice"],
        "rider_available": True,
        "today": "2026-12-10",
    }
    assert repo.get_catalog()["rice"]["in_stock"] is False


def test_repository_persists_pantry_orders_and_escalations(isolated_database):
    pantry = repo.get_pantry()
    pantry[0] = pantry[0].model_copy(update={"qty": 0.5, "days_left": 1})
    repo.save_pantry(pantry, "cook")
    assert {item.item_id: item for item in repo.get_pantry()}["atta"].qty == 0.5

    draft = repo.create_draft(
        [OrderLine(
            item_id="atta", sku="ATTA-5KG", name_en="Wheat flour",
            qty_packs=1, price_inr=260, priority="essential",
        )],
        [],
        run_id=42,
    )
    assert repo.get_draft(draft.draft_id).total_inr == 260
    assert repo.get_order(draft.draft_id)["status"] == "DRAFT"
    repo.set_order_status(draft.draft_id, "PENDING_APPROVAL", decision_reason="OVER_LIMIT")
    assert repo.get_order(draft.draft_id)["decision_reason"] == "OVER_LIMIT"

    escalation_id = repo.create_escalation(
        "APPROVE_ORDER", "Please approve the order", 42, draft.draft_id,
    )
    assert repo.get_open_escalation()["id"] == escalation_id
    resolved = repo.resolve_escalation(escalation_id, "APPROVED", "Looks good")
    assert resolved["run_id"] == 42
    assert resolved["status"] == "APPROVED"
    assert repo.get_open_escalation() is None
