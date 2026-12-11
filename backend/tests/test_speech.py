"""Sarvam speech-to-text and text-to-speech, and audio on the call routes (PRD 15.2). Owner: P3.

Sarvam is never called: speech_common.sarvam_post is replaced with a fake that records the request.
"""
import base64

import pytest
from fastapi.testclient import TestClient

from app import config
from app.call import call_tools, speech_common, store, stt, tts
from app.call.speech_common import SpeechError
from app.main import app
from tests.test_call_tools import GREET, ring, world  # noqa: F401  (the shared fake world fixture)

MP3 = b"ID3fake-mp3-bytes"


@pytest.fixture
def sarvam(monkeypatch, tmp_path):
    """A fake Sarvam. Set .transcript / .fail to change what it does; .calls records each request."""
    class Fake:
        transcript = "दाल ख़त्म हो गई है"
        fail = None
        calls: list = []

    fake = Fake()
    fake.calls = []

    def post(path, **kwargs):
        fake.calls.append((path, kwargs))
        if fake.fail:
            raise SpeechError(fake.fail)
        if path == "/speech-to-text":
            return {"request_id": "r1", "transcript": fake.transcript, "language_code": "hi-IN"}
        return {"request_id": "r2", "audios": [base64.b64encode(MP3).decode()]}

    monkeypatch.setattr(speech_common, "sarvam_key", lambda: "test-key")
    for module in (stt, tts):
        monkeypatch.setattr(module, "sarvam_post", post)
    monkeypatch.setattr(stt, "stt_provider", lambda: "sarvam")
    monkeypatch.setattr(tts, "tts_provider", lambda: "sarvam")
    monkeypatch.setattr(config, "AUDIO_DIR", tmp_path)
    return fake


# ---------------------------------------------------------------- stt / tts on their own

def test_transcribe_sends_the_clip_to_sarvam(sarvam):
    assert stt.transcribe(b"webm-bytes", "audio/webm;codecs=opus") == "दाल ख़त्म हो गई है"
    path, kwargs = sarvam.calls[0]
    assert path == "/speech-to-text"
    assert kwargs["files"]["file"] == ("turn.webm", b"webm-bytes", "audio/webm")
    assert kwargs["data"] == {"model": "saaras:v4", "language_code": "hi-IN", "mode": "transcribe"}


def test_transcribe_without_a_server_provider_falls_back(monkeypatch):
    monkeypatch.setattr(speech_common, "sarvam_key", lambda: "")
    with pytest.raises(SpeechError, match="no server speech-to-text"):
        stt.transcribe(b"x", "audio/webm")


def test_transcribe_rejects_empty_or_huge_clips(sarvam):
    with pytest.raises(SpeechError):
        stt.transcribe(b"", "audio/webm")
    with pytest.raises(SpeechError):
        stt.transcribe(b"x" * (stt.MAX_CLIP_BYTES + 1), "audio/webm")
    assert sarvam.calls == []


def test_synthesize_writes_an_mp3(sarvam, tmp_path):
    assert tts.synthesize("नमस्ते दीदी।", "call1_turn1.mp3") == "/static/audio/call1_turn1.mp3"
    assert (tmp_path / "call1_turn1.mp3").read_bytes() == MP3
    body = sarvam.calls[0][1]["json"]
    assert (body["language_code"], body["output_audio_codec"], body["text"]) == ("hi-IN", "mp3", "नमस्ते दीदी।")


# ---------------------------------------------------------------- the call routes

def test_answer_and_text_turn_come_back_with_audio(world, sarvam):
    client = TestClient(app)
    call_id = ring()
    world.script = [GREET, lambda ctx, cook: call_tools.say(ctx, "ठीक है, नोट कर लिया।")]
    greeting = client.post(f"/api/call/{call_id}/answer").json()
    assert greeting["reply_audio_url"] == f"/static/audio/call{call_id}_turn1.mp3"
    turn = client.post(f"/api/call/{call_id}/turn", json={"text": "dal khatam"}).json()
    assert turn["reply_audio_url"] == f"/static/audio/call{call_id}_turn3.mp3"
    assert [t.audio_url for t in store.get_turns(call_id)] == [greeting["reply_audio_url"], None,
                                                                turn["reply_audio_url"]]


def test_audio_turn_is_transcribed(world, sarvam):
    client = TestClient(app)
    call_id = ring()
    world.script = [GREET, lambda ctx, cook: call_tools.say(ctx, "ठीक है, नोट कर लिया।")]
    client.post(f"/api/call/{call_id}/answer")
    resp = client.post(f"/api/call/{call_id}/turn", files={"audio": ("clip.webm", b"webm-bytes", "audio/webm")})
    assert resp.status_code == 200
    assert resp.json()["transcript"] == "दाल ख़त्म हो गई है"
    assert [t.text for t in store.get_turns(call_id) if t.speaker == "cook"] == ["दाल ख़त्म हो गई है"]


def test_failed_transcription_asks_the_page_to_use_the_browser(world, sarvam):
    client = TestClient(app)
    call_id = ring()
    world.script = [GREET]
    client.post(f"/api/call/{call_id}/answer")
    sarvam.fail = "Sarvam /speech-to-text: HTTP 429: rate limited"
    resp = client.post(f"/api/call/{call_id}/turn", files={"audio": ("clip.webm", b"webm-bytes", "audio/webm")})
    assert resp.status_code == 503 and resp.json()["detail"]["fallback"] == "browser"
    assert "fallback" in world.kinds()
    assert [t.speaker for t in store.get_turns(call_id)] == ["agent"]        # nothing was added to the call


def test_failed_tts_still_answers_without_audio(world, sarvam):
    client = TestClient(app)
    call_id = ring()
    world.script = [GREET]
    sarvam.fail = "Sarvam /text-to-speech: timeout"
    greeting = client.post(f"/api/call/{call_id}/answer").json()
    assert greeting["reply_text"] == "नमस्ते दीदी।" and greeting["reply_audio_url"] is None


def test_audio_turn_for_an_unknown_call_is_404_without_calling_sarvam(world, sarvam):
    resp = TestClient(app).post("/api/call/999/turn", files={"audio": ("clip.webm", b"x", "audio/webm")})
    assert resp.status_code == 404 and sarvam.calls == []


def test_turn_needs_text_or_audio(world, sarvam):
    client = TestClient(app)
    call_id = ring()
    assert client.post(f"/api/call/{call_id}/turn", content=b"not json",
                       headers={"content-type": "application/json"}).status_code == 422
    assert client.post(f"/api/call/{call_id}/turn", files={"other": ("a.txt", b"x")}).status_code == 422
