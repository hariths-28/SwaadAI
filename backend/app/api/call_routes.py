"""Call routes (PRD 9.4).
Tonight: GET /api/call/current, POST /api/call/{call_id}/answer, POST /api/call/{call_id}/turn (JSON {text}),
GET /api/call/{call_id}.
Later: POST /api/call/{call_id}/decline, multipart `audio` on /turn.

Use full paths: this router has no prefix.

Owner: P3. Edit only if you are P3 (PRD Section 7.2)."""

from fastapi import APIRouter

router = APIRouter()
