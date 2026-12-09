"""API smoke tests. Owner: P2. Edit only if you are P2 (PRD Section 7.2).

Grows into: reset -> run morning -> call -> order (PRD 16.2). For now it proves the app starts,
every router is wired in, and the shared contracts import.
"""
from fastapi.testclient import TestClient

from app import contracts
from app.main import app


def test_health():
    with TestClient(app) as client:
        assert client.get("/api/health").json() == {"ok": True}


def test_openapi_lists_health_route():
    with TestClient(app) as client:
        assert "/api/health" in client.get("/openapi.json").json()["paths"]


def test_contracts_import():
    block = contracts.GuardrailBlock("OVER_LIMIT", "₹1,080 is over the ₹800 limit")
    assert block.code == "OVER_LIMIT"
    spec = contracts.ToolSpec(name="ping", description="d", parameters={"type": "object", "properties": {}},
                              fn=lambda ctx: {"ok": True}, kind="read", agents=("ops",), owner="P2")
    assert spec.schema()["function"]["name"] == "ping"
