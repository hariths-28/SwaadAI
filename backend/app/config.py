"""Paths and environment settings shared by every module. Owner: Person 3."""
import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent
DATA_DIR = ROOT_DIR / "data"
STATIC_DIR = BACKEND_DIR / "static"
AUDIO_DIR = STATIC_DIR / "audio"
load_dotenv(ROOT_DIR / ".env")

# Tests point this at a temp file so they never touch the real demo DB.
DB_PATH = Path(os.getenv("SWAAD_DB_PATH") or BACKEND_DIR / "swaad.db")


def env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def env_bool(name: str, default: bool = False) -> bool:
    value = env(name)
    if not value:
        return default
    return value.lower() in {"1", "true", "yes", "on"}


DEMO_MODE = env_bool("DEMO_MODE", True)
PAYMENTS_MOCK = env_bool("PAYMENTS_MOCK", False)
MOCK_NO_RIDER = env_bool("MOCK_NO_RIDER", False)
HOUSEHOLD_ID = 1  # the demo has exactly one household
