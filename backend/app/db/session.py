"""Database engine and session helpers. Owner: P4 (PRD Sections 8.1 and 14.1)."""
from __future__ import annotations

from sqlalchemy import event
from sqlmodel import Session, SQLModel, create_engine

from app.config import settings

_is_sqlite = settings.database_url.startswith("sqlite")
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if _is_sqlite else {},
)


if _is_sqlite:
    @event.listens_for(engine, "connect")
    def _enable_sqlite_wal(dbapi_connection, connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()


def _import_all_models() -> None:
    from app.agent import models as _agent_models
    from app.call import models as _call_models
    from app.db import models as _domain_models

    _ = (_agent_models, _call_models, _domain_models)


def create_all() -> None:
    _import_all_models()
    SQLModel.metadata.create_all(engine)


def drop_all() -> None:
    _import_all_models()
    SQLModel.metadata.drop_all(engine)


def get_session() -> Session:
    return Session(engine)
