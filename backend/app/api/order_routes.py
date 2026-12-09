"""Orders, escalations, payments and rule proposals (PRD 9.4).
Tonight: POST /api/escalations/{id}/approve|reject (-> ops_agent.on_family_reply), GET /api/payments/hold.
Later: GET /api/households/1/orders, POST /api/orders/{id}/deliver, rule-proposal routes,
POST /api/payments/hold, POST /api/payments/close-week.

Use full paths: this router has no prefix.

Owner: P4. Edit only if you are P4 (PRD Section 7.2)."""

from fastapi import APIRouter

router = APIRouter()
