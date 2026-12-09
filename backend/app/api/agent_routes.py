"""Agent routes (PRD 9.4).
Tonight: POST /api/demo/reset, POST /api/demo/run-morning, GET /api/runs/latest, GET /api/runs/{run_id},
GET /api/trace?root_run_id=&after_id=, GET /api/llm/health.
Later: POST /api/evals/run, GET /api/evals/latest, GET /api/scenarios.

Use full paths: this router has no prefix.

Owner: P2. Edit only if you are P2 (PRD Section 7.2)."""

from fastapi import APIRouter

router = APIRouter()
