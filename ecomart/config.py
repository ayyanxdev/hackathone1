"""Application configuration. Secrets are read only from environment variables."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")

DB_PATH = Path(os.getenv("ECOMART_DB_PATH", str(ROOT_DIR / "data" / "ecomart.db")))
OWNER_PIN = os.getenv("ECOMART_OWNER_PIN", "").strip()

AI_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
AI_BASE_URL = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1").strip().rstrip("/")
AI_TEXT_MODEL = os.getenv("GROQ_TEXT_MODEL", "openai/gpt-oss-120b").strip()
AI_VISION_MODEL = os.getenv("GROQ_VISION_MODEL", "qwen/qwen3.8-27b").strip()
AI_TIMEOUT_SECONDS = int(os.getenv("AI_TIMEOUT_SECONDS", "35"))

APP_NAME = "EcoMart"
CURRENCY = "Rs"
