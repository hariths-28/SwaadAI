"""Text-to-speech with provider fallback (PRD 11.1/11.2, U6). Owner: Person 1."""


def synthesize(text: str, out_path: str) -> str:
    """Write audio for `text` under backend/static/audio/ and return its URL path,
    e.g. "/static/audio/call12_turn3.mp3"."""
    raise NotImplementedError
