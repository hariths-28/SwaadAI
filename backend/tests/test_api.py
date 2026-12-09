"""API tests. Owner: Person 3. Target (PRD 13.3): reset -> run-morning -> answer -> 3 text turns -> order exists."""
from fastapi.testclient import TestClient

from app import contracts as c
from app.main import app


def test_health_and_seeded_data():
    with TestClient(app) as client:
        assert client.get("/api/health").json() == {"ok": True}
        assert client.post("/api/demo/reset").json() == {"ok": True}

        pantry = client.get("/api/households/1/pantry").json()
        assert len(pantry) == len(c.load_items())
        assert {"item_id", "name_hi", "qty", "days_left", "confidence"} <= pantry[0].keys()

        settings = client.get("/api/households/1/settings").json()
        assert settings["household"]["cook_name"] == "Sunita"
        assert len(settings["members"]) == 4


def test_stubs_return_contract_shapes():
    reports = c.parse_stock("dal khatam ho gayi, aloo thode bache hain")
    assert {r.item_id for r in reports} >= {"toor_dal", "potato"}

    menus = c.plan_menus({}, [], c.load_dishes(), [], "2026-12-10")
    assert [m.index for m in menus] == [1, 2, 3]
    assert c.parse_menu_choice("pehla wala", menus) == 1

    lines = c.build_reorder([], c.load_catalog())
    decision = c.decide(lines, [], {"auto_limit_inr": 800}, None, True)
    assert decision.action in {"auto", "ask_family", "none"}
