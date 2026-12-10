"""P2's own engine/session for the agent tables (agent_run, trace_event, eval_result).

Same SQLite file as P4's domain tables (settings.database_url), WAL mode so background threads can write.
If P4 later exposes a shared Base/SessionLocal, change the two imports in agent/models.py and agent/store.py.
"""
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings

engine = create_engine(settings.database_url, connect_args={"check_same_thread": False})


@event.listens_for(engine, "connect")
def _sqlite_pragmas(dbapi_conn, _):
    cur = dbapi_conn.cursor()
    cur.execute("PRAGMA journal_mode=WAL")
    cur.execute("PRAGMA busy_timeout=5000")
    cur.close()


SessionLocal = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def create_agent_tables() -> None:
    import app.agent.models  # noqa: F401  (registers tables)
    Base.metadata.create_all(engine)


def reset_agent_tables() -> None:
    import app.agent.models  # noqa: F401
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
