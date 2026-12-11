"""Text-to-speech for the agent's Hindi replies (PRD 15.2).

    synthesize(text, out_path) -> str          # URL path, e.g. "/static/audio/call12_turn3.mp3"
    audio_for_turn(call_id, turn) -> str|None  # used by call_routes; None => browser speechSynthesis

Tries Sarvam (POST /text-to-speech, Hindi, MP3) with an 8 s timeout and saves the clip under
backend/static/audio/. On any failure, or with TTS_PROVIDER=browser, the reply goes out with
reply_audio_url = null and the /call page speaks it with the browser instead (U6). The call never waits
on TTS failing twice: one attempt per reply.

Only the HTTP routes call this, never the agents, the tests or the evals runner, so Sarvam credits are
spent only on real calls.

Settings (.env): TTS_PROVIDER=sarvam|browser, SARVAM_API_KEY, optional SARVAM_TTS_MODEL (default bulbul:v3),
SARVAM_TTS_SPEAKER (default priya), SARVAM_TTS_PACE (default 1.0).

Owner: P3. Edit only if you are P3 (PRD Section 7.2)."""
from __future__ import annotations

import base64
import logging
from pathlib import Path

from app import config
from app.call.speech_common import LANGUAGE, SpeechError, env, provider_order, sarvam_post
from app.config import settings

log = logging.getLogger(__name__)

MAX_CHARS = 2500   # Sarvam's limit per request; our replies are far shorter


def tts_provider() -> str:
    return settings.tts_provider


def synthesize(text: str, out_path: str) -> str:
    """Write speech for `text` to backend/static/audio/<out_path> and return its URL path."""
    text = (text or "").strip()
    if not text:
        raise SpeechError("nothing to say")
    errors = []
    for provider in provider_order(tts_provider()):
        try:
            if provider == "sarvam":
                audio = _sarvam(text[:MAX_CHARS])
                target = Path(config.AUDIO_DIR) / Path(out_path).name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(audio)
                return f"/static/audio/{target.name}"
        except (SpeechError, OSError) as e:
            errors.append(str(e))
    raise SpeechError("; ".join(errors) or f"no server text-to-speech configured (TTS_PROVIDER={tts_provider()})")


def audio_for_turn(call_id: int, turn) -> str | None:
    """Audio URL for one agent turn, made once and remembered on the turn. None => use the browser."""
    if turn is None or turn.speaker != "agent":
        return None
    if turn.audio_url:
        return turn.audio_url
    try:
        url = synthesize(turn.text, f"call{call_id}_turn{turn.seq}.mp3")
    except SpeechError as e:
        log.warning("TTS fell back to the browser for call %s turn %s: %s", call_id, turn.seq, e)
        return None
    from app.call import store
    store.set_turn_audio(turn.id, url)
    return url


def _sarvam(text: str) -> bytes:
    body = sarvam_post("/text-to-speech", json={
        "text": text,
        "language_code": LANGUAGE,
        "model": env("SARVAM_TTS_MODEL", "bulbul:v3"),
        "speaker": env("SARVAM_TTS_SPEAKER", "priya"),
        "pace": float(env("SARVAM_TTS_PACE", "1.0")),
        "output_audio_codec": "mp3",
    })
    audios = body.get("audios")
    if not isinstance(audios, list) or not audios:
        raise SpeechError("Sarvam /text-to-speech: no audio in the response")
    try:
        return base64.b64decode("".join(audios))
    except ValueError as e:
        raise SpeechError("Sarvam /text-to-speech: audio was not valid base64") from e
