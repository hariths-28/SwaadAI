"""Environment loading and shared paths. Owner: P2. PRD Section 8.4.

Import values from here instead of calling os.getenv() in your own module:
    from app.config import settings, DATA_DIR
"""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent
DATA_DIR = ROOT_DIR / "data"
SCENARIOS_DIR = DATA_DIR / "scenarios"
STATIC_DIR = BACKEND_DIR / "static"
AUDIO_DIR = STATIC_DIR / "audio"

load_dotenv(ROOT_DIR / ".env")


def _str(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def _int(name: str, default: int) -> int:
    value = _str(name)
    return int(value) if value else default


def _bool(name: str, default: bool) -> bool:
    value = _str(name)
    return value.lower() in {"1", "true", "yes", "on"} if value else default


def _database_url() -> str:
    # A relative SQLite path is resolved against backend/, whichever folder you start from.
    url = _str("DATABASE_URL", "sqlite:///./swaad.db")
    prefix = "sqlite:///./"
    if url.startswith(prefix):
        return f"sqlite:///{(BACKEND_DIR / url[len(prefix):]).as_posix()}"
    return url


@dataclass(frozen=True)
class Settings:
    # P2: LLM and agent engine
    llm_provider: str = _str("LLM_PROVIDER", "openai_compat")
    llm_base_url: str = _str("LLM_BASE_URL")
    llm_api_key: str = _str("LLM_API_KEY")
    llm_model: str = _str("LLM_MODEL")
    llm_fast_model: str = _str("LLM_FAST_MODEL") or _str("LLM_MODEL")
    llm_timeout_s: int = _int("LLM_TIMEOUT_S", 20)
    llm_max_retries: int = _int("LLM_MAX_RETRIES", 6)       # 429/5xx retries; the SDK waits as the provider asks
    agent_max_steps: int = _int("AGENT_MAX_STEPS", 20)
    call_agent_max_steps: int = _int("CALL_AGENT_MAX_STEPS", 4)
    demo_mode: bool = _bool("DEMO_MODE", True)
    public_base_url: str = _str("PUBLIC_BASE_URL")
    scheduler_enabled: bool = _bool("SCHEDULER_ENABLED", False)
    morning_time: str = _str("MORNING_TIME", "07:00")        # HH:MM, India time

    # P3: call and voice
    stt_provider: str = _str("STT_PROVIDER", "browser")
    tts_provider: str = _str("TTS_PROVIDER", "browser")
    gnani_api_key: str = _str("GNANI_API_KEY")
    sarvam_api_key: str = _str("SARVAM_API_KEY")

    # P4: data, payments, messaging
    database_url: str = _database_url()
    payments_mock: bool = _bool("PAYMENTS_MOCK", True)
    whatsapp_enabled: bool = _bool("WHATSAPP_ENABLED", False)
    mock_no_rider: bool = _bool("MOCK_NO_RIDER", False)
    pinelabs_client_id: str = _str("PINELABS_CLIENT_ID")
    pinelabs_client_secret: str = _str("PINELABS_CLIENT_SECRET")
    pinelabs_base_url: str = _str("PINELABS_BASE_URL", "https://pluraluat.v2.pinepg.in")
    whatsapp_token: str = _str("WHATSAPP_TOKEN")
    whatsapp_phone_number_id: str = _str("WHATSAPP_PHONE_NUMBER_ID")
    whatsapp_verify_token: str = _str("WHATSAPP_VERIFY_TOKEN")
    whatsapp_app_secret: str = _str("WHATSAPP_APP_SECRET")
    whatsapp_graph_api_version: str = _str("WHATSAPP_GRAPH_API_VERSION")
    family_whatsapp_number: str = _str("FAMILY_WHATSAPP_NUMBER")


settings = Settings()
HOUSEHOLD_ID = 1  # the demo has exactly one household
