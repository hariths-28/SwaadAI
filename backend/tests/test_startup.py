"""App start-up: a brand-new database gets its tables and the demo household."""
from app import main
from app.db import repo, seed, session


def test_new_database_is_seeded_once(monkeypatch):
    calls = []
    monkeypatch.setattr(session, "create_all", lambda: calls.append("create_all"))
    monkeypatch.setattr(seed, "reset_all", lambda scenario=None: calls.append("reset_all"))

    def missing(hid=1):
        raise LookupError("Household 1 does not exist")

    monkeypatch.setattr(repo, "get_household", missing)
    main.ensure_database()
    assert calls == ["create_all", "reset_all"]


def test_existing_household_is_left_alone(monkeypatch):
    calls = []
    monkeypatch.setattr(session, "create_all", lambda: calls.append("create_all"))
    monkeypatch.setattr(seed, "reset_all", lambda scenario=None: calls.append("reset_all"))
    monkeypatch.setattr(repo, "get_household", lambda hid=1: {"id": 1})
    main.ensure_database()
    assert calls == ["create_all"]
