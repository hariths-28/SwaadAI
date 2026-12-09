"""Database engine, sessions and seeding from data/. Owner: Person 3."""
import json
from collections.abc import Iterator

from sqlmodel import Session, SQLModel, create_engine

from app import models  # noqa: F401  (registers the tables)
from app.config import DATA_DIR, DB_PATH, HOUSEHOLD_ID
from app.contracts import items_by_id

engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})


def create_db() -> None:
    SQLModel.metadata.create_all(engine)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: `session: Session = Depends(get_session)`."""
    with Session(engine) as session:
        yield session


def _read(name: str):
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def seed() -> None:
    """Drop everything and reload the demo household + pantry from data/."""
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)

    hh = _read("default_household.json")
    pantry = _read("default_pantry.json")
    items = items_by_id()

    with Session(engine) as s:
        s.add(models.Household(**hh["household"]))
        s.flush()
        for m in hh["members"]:
            s.add(models.Member(household_id=HOUSEHOLD_ID, **m))
        for r in hh["rules"]:
            s.add(models.Rule(household_id=HOUSEHOLD_ID, **r))
        for p in pantry:
            s.add(models.PantryItemRow(household_id=HOUSEHOLD_ID, unit=items[p["item_id"]]["unit"], **p))
        s.commit()


def is_seeded() -> bool:
    with Session(engine) as s:
        return s.get(models.Household, HOUSEHOLD_ID) is not None
