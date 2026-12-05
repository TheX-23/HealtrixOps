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
    AI_MODULE_TIMEOUT: float = float(os.getenv("AI_MODULE_TIMEOUT", "40.0"))
    USE_MOCK_AI: bool = os.getenv("USE_MOCK_AI", "true").lower() == "true"

    # Member 4: Execution & Monitoring Integration
    EXECUTION_MODULE_URL: str = os.getenv("EXECUTION_MODULE_URL", "").strip()
    EXECUTION_MODULE_TIMEOUT: float = float(os.getenv("EXECUTION_MODULE_TIMEOUT", "15.0"))
    USE_MOCK_EXECUTION: bool = os.getenv("USE_MOCK_EXECUTION", "true").lower() == "true"
    RECOVERY_MODE: str = os.getenv("RECOVERY_MODE", "disabled").strip().lower()  # disabled | mock | isolated_demo
    RECOVERY_KILL_SWITCH: bool = os.getenv("RECOVERY_KILL_SWITCH", "false").lower() == "true"
    APPROVAL_EXPIRY_MINUTES: int = int(os.getenv("APPROVAL_EXPIRY_MINUTES", "60"))

    # Demo Seeding
    AUTO_SEED_DEMO_DATA: bool = os.getenv("AUTO_SEED_DEMO_DATA", "true").lower() == "true"

    # Authentication & Authorization (server-side token RBAC)
    AUTH_ENABLED: bool = os.getenv("AUTH_ENABLED", "true").lower() == "true"
    ADMIN_API_TOKEN: str = os.getenv("ADMIN_API_TOKEN", "").strip()
    OPERATOR_API_TOKEN: str = os.getenv("OPERATOR_API_TOKEN", "").strip()
    MONITORING_API_TOKEN: str = os.getenv("MONITORING_API_TOKEN", "").strip()
    EXECUTOR_API_TOKEN: str = os.getenv("EXECUTOR_API_TOKEN", "").strip()
    AI_ADMIN_DIAGNOSTICS_TOKEN: str = os.getenv("AI_ADMIN_DIAGNOSTICS_TOKEN", "").strip()

    MONITORING_FILESYSTEM: str = os.getenv("MONITORING_FILESYSTEM", os.path.abspath(os.sep))
    MONITORING_SCOPE: str = os.getenv("MONITORING_SCOPE", "Backend runtime")

    # Monitoring & Auto-Detection Policies
    MONITORING_ENABLED: bool = os.getenv("MONITORING_ENABLED", "true").lower() == "true"
    MONITORING_INTERVAL_SECONDS: float = float(os.getenv("MONITORING_INTERVAL_SECONDS", "15.0"))
    MONITORING_CPU_WARNING: float = float(os.getenv("MONITORING_CPU_WARNING", "75.0"))
    MONITORING_CPU_CRITICAL: float = float(os.getenv("MONITORING_CPU_CRITICAL", "85.0"))
    MONITORING_MEMORY_WARNING: float = float(os.getenv("MONITORING_MEMORY_WARNING", "80.0"))
    MONITORING_MEMORY_CRITICAL: float = float(os.getenv("MONITORING_MEMORY_CRITICAL", "85.0"))
    MONITORING_DISK_WARNING: float = float(os.getenv("MONITORING_DISK_WARNING", "85.0"))
    MONITORING_DISK_CRITICAL: float = float(os.getenv("MONITORING_DISK_CRITICAL", "90.0"))
    MONITORING_CONSECUTIVE_VIOLATIONS: int = int(os.getenv("MONITORING_CONSECUTIVE_VIOLATIONS", "2"))
    MONITORING_HYSTERESIS_MARGIN: float = float(os.getenv("MONITORING_HYSTERESIS_MARGIN", "5.0"))
    MONITORING_COOLDOWN_SECONDS: int = int(os.getenv("MONITORING_COOLDOWN_SECONDS", "300"))
    MONITORING_TARGETS_RAW: str = os.getenv("MONITORING_TARGETS", "").strip()

    @property
    def MONITORING_TARGETS(self) -> List[str]:
        return [t.strip() for t in self.MONITORING_TARGETS_RAW.split(",") if t.strip()]

    # Logging
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()


settings = Settings()
