"""Application configuration loaded from environment variables."""

import os
from pathlib import Path
from typing import List
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


class Settings:
    """Centralized configuration settings."""

    APP_NAME: str = os.getenv(
        "APP_NAME", "Autonomous IT Incident Triage & Runbook Execution Agent"
    )
    APP_ENV: str = os.getenv("APP_ENV", "development")
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))

    # Database
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", f"sqlite:///{(BASE_DIR / 'data' / 'healtrixops.db').as_posix()}"
    )

    # CORS
    CORS_ORIGINS_RAW: str = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://localhost:5173,http://127.0.0.1:3000,http://127.0.0.1:5173",
    )

    @property
    def CORS_ORIGINS(self) -> List[str]:
        return [
            origin.strip()
            for origin in self.CORS_ORIGINS_RAW.split(",")
            if origin.strip()
        ]

    # Member 3: AI Module Integration
    AI_MODULE_URL: str = os.getenv("AI_MODULE_URL", "").strip()
    AI_MODULE_TIMEOUT: float = float(os.getenv("AI_MODULE_TIMEOUT", "10.0"))
    USE_MOCK_AI: bool = os.getenv("USE_MOCK_AI", "true").lower() == "true"

    # Member 4: Execution & Monitoring Integration
    EXECUTION_MODULE_URL: str = os.getenv("EXECUTION_MODULE_URL", "").strip()
    EXECUTION_MODULE_TIMEOUT: float = float(os.getenv("EXECUTION_MODULE_TIMEOUT", "15.0"))
    USE_MOCK_EXECUTION: bool = os.getenv("USE_MOCK_EXECUTION", "true").lower() == "true"

    # Demo Seeding
    AUTO_SEED_DEMO_DATA: bool = os.getenv("AUTO_SEED_DEMO_DATA", "true").lower() == "true"

    # Logging
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()


settings = Settings()
