"""Call routes (PRD 9.4), used by P1's /call screen.

GET /api/call/current, POST /api/call/{call_id}/answer, POST /api/call/{call_id}/turn (JSON {text}),
POST /api/call/{call_id}/decline (U1), GET /api/call/{call_id}.
Later: multipart `audio` on /turn.

/api/call/current can report status "SCHEDULED": a retry that will start ringing soon (demo: 30 s).
Show it as "no call yet" (or "calling again soon"); it switches to RINGING by itself.

Use full paths: this router has no prefix.

Owner: P3. Edit only if you are P3 (PRD Section 7.2)."""
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.call import call_agent
from app.contracts import TurnResponse

router = APIRouter(tags=["call"])


class TurnIn(BaseModel):
    text: str = ""


class CurrentCall(BaseModel):
    call_id: int
    status: str            # SCHEDULED | RINGING | IN_PROGRESS | ENDED | MISSED
    cook_name: Optional[str]
    salutation: str


def _http(fn, *args):
    try:
        return fn(*args)
    except call_agent.CallNotFound as e:
        raise HTTPException(status_code=404, detail=str(e))
    except call_agent.CallStateError as e:
        raise HTTPException(status_code=409, detail=str(e))


# Declared before /api/call/{call_id} so "current" is not read as a call id.
@router.get("/api/call/current", response_model=Optional[CurrentCall])
def current_call():
    return call_agent.current_call_view()


@router.post("/api/call/{call_id}/answer", response_model=TurnResponse)
def answer_call(call_id: int):
    return _http(call_agent.answer, call_id)


@router.post("/api/call/{call_id}/turn", response_model=TurnResponse)
def cook_turn(call_id: int, body: TurnIn):
    return _http(call_agent.handle_turn, call_id, body.text)


@router.post("/api/call/{call_id}/decline")
def decline_call(call_id: int) -> dict:
    _http(call_agent.decline, call_id)
    return {"ok": True}


@router.get("/api/call/{call_id}")
def get_call(call_id: int) -> dict:
    return _http(call_agent.call_view, call_id)
