"""Call routes (PRD 9.4), used by P1's /call screen.

GET  /api/call/current
POST /api/call/{call_id}/answer        -> TurnResponse (greeting)
POST /api/call/{call_id}/turn          -> TurnResponse. Body: JSON {"text": "..."} (browser speech or the
                                          text box), OR multipart/form-data with an `audio` file (a
                                          MediaRecorder clip, e.g. audio/webm). Audio is transcribed with
                                          Sarvam; if that fails the answer is 503 {"detail": {"fallback":
                                          "browser", ...}}: switch to browser speech or typing and resend.
POST /api/call/{call_id}/decline       -> {"ok": true} (U1)
GET  /api/call/{call_id}

reply_audio_url in a TurnResponse is an MP3 of the agent's line made with Sarvam (TTS_PROVIDER=sarvam), or
null: then speak reply_text with the browser's speechSynthesis (hi-IN).

/api/call/current can report status "SCHEDULED": a retry that will start ringing soon (demo: 30 s).
Show it as "no call yet" (or "calling again soon"); it switches to RINGING by itself.

Use full paths: this router has no prefix.

Owner: P3. Edit only if you are P3 (PRD Section 7.2)."""
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from app.call import call_agent, store, stt, tts
from app.call.speech_common import SpeechError
from app.contracts import TurnResponse

router = APIRouter(tags=["call"])


class TurnIn(BaseModel):
    text: str = ""


class CurrentCall(BaseModel):
    call_id: int
    status: str            # SCHEDULED | RINGING | IN_PROGRESS | ENDED | MISSED
    cook_name: Optional[str]
    salutation: str
    attempt: int = 1       # 1 = first call today, 2 = the retry
    max_attempts: int = 2  # MISSED with attempt == max_attempts: no more calls today


def _http(fn, *args):
    try:
        return fn(*args)
    except call_agent.CallNotFound as e:
        raise HTTPException(status_code=404, detail=str(e))
    except call_agent.CallStateError as e:
        raise HTTPException(status_code=409, detail=str(e))


def _with_audio(call_id: int, resp: TurnResponse) -> TurnResponse:
    """Attach a spoken version of the agent's latest line, if server TTS is on and works."""
    url = tts.audio_for_turn(call_id, store.latest_agent_turn(call_id))
    return resp.model_copy(update={"reply_audio_url": url}) if url else resp


def _transcribe(call_id: int, audio: bytes, mime: str) -> str:
    _http(store.get_call, call_id)                       # 404 before spending a Sarvam request
    try:
        return stt.transcribe(audio, mime)
    except SpeechError as e:
        call = store.get_call(call_id)
        store.trace_log(call.call_run_id or call.root_run_id, "call", "fallback", "stt",
                        {"call_id": call_id, "reason": str(e), "use": "browser speech or typing"})
        raise HTTPException(status_code=503, detail={"fallback": "browser", "error": str(e)})


# Declared before /api/call/{call_id} so "current" is not read as a call id.
@router.get("/api/call/current", response_model=Optional[CurrentCall])
def current_call():
    return call_agent.current_call_view()


@router.post("/api/call/{call_id}/answer", response_model=TurnResponse)
def answer_call(call_id: int):
    return _with_audio(call_id, _http(call_agent.answer, call_id))


@router.post("/api/call/{call_id}/turn", response_model=TurnResponse,
             openapi_extra={"requestBody": {"content": {
                 "application/json": {"schema": TurnIn.model_json_schema()},
                 "multipart/form-data": {"schema": {"type": "object", "properties": {
                     "audio": {"type": "string", "format": "binary"}}}}}}})
async def cook_turn(call_id: int, request: Request):
    if request.headers.get("content-type", "").startswith("multipart/form-data"):
        form = await request.form()
        upload = form.get("audio")
        if upload is None or not hasattr(upload, "read"):
            raise HTTPException(status_code=422, detail="multipart body needs an `audio` file")
        audio = await upload.read()
        text = await run_in_threadpool(_transcribe, call_id, audio, upload.content_type or "audio/webm")
    else:
        try:
            text = TurnIn.model_validate(await request.json()).text
        except ValueError as e:
            raise HTTPException(status_code=422, detail=f"expected JSON {{\"text\": ...}}: {e}")
    resp = await run_in_threadpool(_http, call_agent.handle_turn, call_id, text)
    return await run_in_threadpool(_with_audio, call_id, resp)


@router.post("/api/call/{call_id}/decline")
def decline_call(call_id: int) -> dict:
    _http(call_agent.decline, call_id)
    return {"ok": True}


@router.get("/api/call/{call_id}")
def get_call(call_id: int) -> dict:
    return _http(call_agent.call_view, call_id)
