"""Household routes (PRD 9.4).
Tonight: GET /api/households/1/today (TodayView), GET /api/households/1/pantry.
Later: PATCH /api/households/1/pantry/{item_id}, GET/PUT /api/households/1/settings,
GET/POST /api/demo/flags.

Use full paths: this router has no prefix.

Owner: P4. Edit only if you are P4 (PRD Section 7.2)."""

from fastapi import APIRouter

router = APIRouter()
