"""Shared bits for stt.py and tts.py: provider choice, Sarvam settings, one HTTP helper.

Provider order (PRD 15.2, with Sarvam replacing Gnani as primary): the configured provider first, then
Sarvam if a key is set, then the browser. "browser" means the /call page does the speech itself
(webkitSpeechRecognition / speechSynthesis), so the server returns no audio and expects text.

Owner: P3. Edit only if you are P3 (PRD Section 7.2)."""
from __future__ import annotations

import os

import httpx

from app.config import settings

SARVAM_BASE_URL = "https://api.sarvam.ai"
TIMEOUT_S = 8.0           # PRD 15.2: 8 s per provider, then fall back
LANGUAGE = "hi-IN"


class SpeechError(RuntimeError):
    """No server-side provider could do the job. The caller falls back to the browser."""


def sarvam_key() -> str:
    return settings.sarvam_api_key


def provider_order(configured: str) -> list[str]:
    """Server-side providers to try, in order. Gnani is not wired up (the team chose Sarvam)."""
    order = []
    for name in (configured.lower().strip(), "sarvam"):
        if name == "sarvam" and sarvam_key() and name not in order:
            order.append(name)
    return order


def sarvam_post(path: str, **kwargs) -> dict:
    """POST to Sarvam with the subscription key; returns the JSON body or raises SpeechError."""
    try:
        r = httpx.post(f"{SARVAM_BASE_URL}{path}", headers={"api-subscription-key": sarvam_key()},
                       timeout=TIMEOUT_S, **kwargs)
    except httpx.HTTPError as e:
        raise SpeechError(f"Sarvam {path}: {type(e).__name__}: {e}") from e
    if r.status_code != 200:
        try:
            message = r.json().get("error", {}).get("message", r.text[:200])
        except ValueError:
            message = r.text[:200]
        raise SpeechError(f"Sarvam {path}: HTTP {r.status_code}: {message}")
    try:
        return r.json()
    except ValueError as e:
        raise SpeechError(f"Sarvam {path}: response was not JSON") from e


def env(name: str, default: str) -> str:
    return (os.getenv(name) or default).strip()
