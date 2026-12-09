"""Speech-to-text with provider fallback gnani -> sarvam -> browser (PRD 11.1/11.2, U6). Owner: Person 1."""


def transcribe(audio_bytes: bytes, mime: str) -> str:
    """Return the cook's words as text. 8 s timeout per provider; fall back on error."""
    raise NotImplementedError
