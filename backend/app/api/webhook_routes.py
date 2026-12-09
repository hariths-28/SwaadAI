"""Provider webhooks (PRD 9.4, 15.3, 15.4). Later:
GET /webhooks/whatsapp (echo hub.challenge), POST /webhooks/whatsapp, POST /webhooks/pinelabs.

Use full paths: this router has no prefix.

Owner: P4. Edit only if you are P4 (PRD Section 7.2)."""

from fastapi import APIRouter

router = APIRouter()
