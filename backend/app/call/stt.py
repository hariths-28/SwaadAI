"""Speech-to-text for the cook's voice (PRD 15.2).

    transcribe(audio_bytes, mime) -> str

Used when the /call page uploads a recorded clip (multipart `audio` on POST /api/call/{id}/turn). Tries
Sarvam (POST /speech-to-text, model saaras:v4, Hindi) with an 8 s timeout. If no server provider is set
up or it fails, raises SpeechError: the route answers 503 with {"fallback": "browser"} and the page uses
browser speech recognition or the text box instead (U6).

Settings (.env): STT_PROVIDER=sarvam|browser, SARVAM_API_KEY, optional SARVAM_STT_MODEL (default saaras:v4).

Owner: P3. Edit only if you are P3 (PRD Section 7.2)."""
from __future__ import annotations

from app.call.speech_common import LANGUAGE, SpeechError, env, provider_order, sarvam_post
from app.config import settings

MAX_CLIP_BYTES = 5 * 1024 * 1024   # one cook turn is a few seconds; Sarvam's REST endpoint takes < 30 s

_EXTENSIONS = {"webm": "webm", "ogg": "ogg", "wav": "wav", "x-wav": "wav", "mpeg": "mp3", "mp3": "mp3",
               "mp4": "m4a", "m4a": "m4a", "aac": "aac", "flac": "flac", "opus": "opus"}


def stt_provider() -> str:
    return settings.stt_provider


def transcribe(audio_bytes: bytes, mime: str) -> str:
    if not audio_bytes:
        raise SpeechError("empty audio clip")
    if len(audio_bytes) > MAX_CLIP_BYTES:
        raise SpeechError(f"audio clip too large ({len(audio_bytes)} bytes)")
    errors = []
    for provider in provider_order(stt_provider()):
        try:
            if provider == "sarvam":
                return _sarvam(audio_bytes, mime)
        except SpeechError as e:
            errors.append(str(e))
    raise SpeechError("; ".join(errors) or f"no server speech-to-text configured (STT_PROVIDER={stt_provider()})")


def _sarvam(audio_bytes: bytes, mime: str) -> str:
    base_mime = (mime or "audio/webm").split(";")[0].strip().lower()
    ext = _EXTENSIONS.get(base_mime.split("/")[-1], "webm")
    body = sarvam_post(
        "/speech-to-text",
        files={"file": (f"turn.{ext}", audio_bytes, base_mime)},
        data={"model": env("SARVAM_STT_MODEL", "saaras:v4"), "language_code": LANGUAGE, "mode": "transcribe"},
    )
    transcript = body.get("transcript")
    if not isinstance(transcript, str):
        raise SpeechError("Sarvam /speech-to-text: no transcript in the response")
    return transcript.strip()
