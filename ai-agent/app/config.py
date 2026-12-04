"""Configuration for the AI Agent module."""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


class Settings:
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "").strip()
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()

    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()

    AI_PRIMARY_PROVIDER: str = os.getenv("AI_PRIMARY_PROVIDER", "groq").strip().lower()
    AI_FALLBACK_PROVIDER: str = os.getenv("AI_FALLBACK_PROVIDER", "gemini").strip().lower()

    AI_TIMEOUT: float = float(os.getenv("AI_TIMEOUT", "15"))
    AI_TOTAL_DEADLINE: float = float(os.getenv("AI_TOTAL_DEADLINE", "35"))
    AI_MAX_RETRIES: int = int(os.getenv("AI_MAX_RETRIES", "1"))

    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8001"))
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()

    APP_ENV: str = os.getenv("APP_ENV", "development").strip().lower()
    ADMIN_DIAGNOSTICS_TOKEN: str = os.getenv("ADMIN_DIAGNOSTICS_TOKEN", "").strip()


settings = Settings()
