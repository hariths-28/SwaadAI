"""FastAPI app and all routes (PRD 9.3). Owner: Person 3.

Starter routes only. Add the rest of 9.3 here; call brain functions through app.contracts
until Person 2's real versions land.
"""
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session, select

from app.config import AUDIO_DIR, HOUSEHOLD_ID, STATIC_DIR
from app.contracts import PantryItem, compute_days_left, items_by_id
from app.db import create_db, get_session, is_seeded, seed
from app.models import Household, Member, PantryItemRow, Rule


@asynccontextmanager
async def lifespan(app: FastAPI):
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    create_db()
    if not is_seeded():
        seed()
    yield


app = FastAPI(title="Swaad.ai", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/api/health")
def health() -> dict:
    return {"ok": True}


@app.post("/api/demo/reset")
def demo_reset() -> dict:
    seed()
    return {"ok": True}


@app.get("/api/households/1/pantry")
def get_pantry(session: Session = Depends(get_session)) -> list[PantryItem]:
    items = items_by_id()
    rows = session.exec(select(PantryItemRow).where(PantryItemRow.household_id == HOUSEHOLD_ID)).all()
    return [
        PantryItem(item_id=r.item_id, name_en=items[r.item_id]["name_en"], name_hi=items[r.item_id]["name_hi"],
                   qty=r.qty, unit=r.unit, daily_use=r.daily_use, confidence=r.confidence,
                   last_confirmed=r.last_confirmed, days_left=compute_days_left(r.qty, r.daily_use))
        for r in rows
    ]


@app.get("/api/households/1/settings")
def get_settings(session: Session = Depends(get_session)) -> dict:
    return {
        "household": session.get(Household, HOUSEHOLD_ID),
        "members": session.exec(select(Member).where(Member.household_id == HOUSEHOLD_ID)).all(),
        "rules": session.exec(select(Rule).where(Rule.household_id == HOUSEHOLD_ID)).all(),
    }
