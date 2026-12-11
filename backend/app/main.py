"""FastAPI app. Owner: P2 — nobody else edits this file (PRD Section 17).

Every router is already included. Add your routes in your own api/*_routes.py file, using the full
path from PRD Section 9.4 (e.g. "/api/call/current", "/webhooks/whatsapp", "/mock/shop/orders").
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api import (
    agent_routes,      # P2
    call_routes,       # P3
    household_routes,  # P4
    mock_routes,       # P4
    order_routes,      # P4
    webhook_routes,    # P4
)
from app.agent import scheduler
from app.config import AUDIO_DIR, STATIC_DIR

AUDIO_DIR.mkdir(parents=True, exist_ok=True)

def ensure_database() -> None:
    """Create the tables, and load the demo household if the database is new.

    Without this, a fresh install answered every screen with 500 "no such table" until someone
    called POST /api/demo/reset by hand. An existing household is never touched."""
    from app.db import repo, seed, session

    session.create_all()
    try:
        repo.get_household()
    except LookupError:
        seed.reset_all()


@asynccontextmanager
async def lifespan(_: FastAPI):
    ensure_database()
    scheduler.start()            # no-op unless SCHEDULER_ENABLED=true
    yield
    scheduler.stop()


app = FastAPI(title="Swaad.ai", lifespan=lifespan)

# The frontend normally reaches us through Next.js rewrites (same origin); CORS only matters
# when someone calls the backend directly from the dev server.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

for module in (agent_routes, call_routes, household_routes, order_routes, webhook_routes, mock_routes):
    app.include_router(module.router)


@app.get("/api/health")
def health() -> dict:
    return {"ok": True}


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    """The backend has no home page; send visitors to the API docs instead of a 404."""
    return RedirectResponse("/docs")
