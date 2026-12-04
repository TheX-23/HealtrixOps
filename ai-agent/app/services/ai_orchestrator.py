"""Dual-provider AI orchestrator: Groq -> Gemini -> Rule-based fallback."""

import json
import logging
import time
from datetime import datetime, timezone
from typing import Dict, Optional

from app.config import settings
from app.providers.gemini_provider import gemini_provider
from app.providers.groq_provider import groq_provider
from app.schemas import IncidentAnalysisRequest, IncidentAnalysisResponse
from app.services.fallback_engine import fallback_engine
from app.services.runbook_selector import runbook_selector

logger = logging.getLogger("healtrixops.ai")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class AIOrchestrator:
    """Coordinates primary, secondary, and rule-based fallback analysis with telemetry."""

    def __init__(self) -> None:
        self.last_successful_provider: Optional[str] = None
        self.last_successful_api_request: Optional[str] = None
        self.last_failed_api_request: Optional[str] = None
        self.api_verified: Dict[str, bool] = {"groq": False, "gemini": False}
        self.provider_latency_ms: Dict[str, Optional[int]] = {"groq": None, "gemini": None}

    def record_provider_success(self, provider: str, latency_ms: int) -> None:
        self.last_successful_provider = provider
        self.last_successful_api_request = _now_iso()
        if provider in self.api_verified:
            self.api_verified[provider] = True
            self.provider_latency_ms[provider] = latency_ms

    def record_provider_failure(self, provider: str) -> None:
        self.last_failed_api_request = _now_iso()
        if provider in self.api_verified:
            self.api_verified[provider] = False

    def _runbooks_summary(self) -> str:
        return json.dumps(runbook_selector.list_runbooks(), indent=2)

    def analyze(self, request: IncidentAnalysisRequest) -> IncidentAnalysisResponse:
        runbooks_summary = self._runbooks_summary()

        # 1. Try Primary Provider (Groq)
        start_groq = time.perf_counter()
        try:
            raw = groq_provider.analyze(request, runbooks_summary)
            raw = runbook_selector.enforce_policy(raw)
            raw["provider"] = "groq"
            raw["fallback_used"] = False
            validated = IncidentAnalysisResponse(**raw)
            latency_ms = max(1, int((time.perf_counter() - start_groq) * 1000))
            self.record_provider_success("groq", latency_ms)
            return validated
        except Exception as exc:
            self.record_provider_failure("groq")
            logger.warning("Primary provider (groq) failed: %s", type(exc).__name__)

        # 2. Try Secondary Provider (Gemini)
        start_gemini = time.perf_counter()
        try:
            raw = gemini_provider.analyze(request, runbooks_summary)
            raw = runbook_selector.enforce_policy(raw)
            raw["provider"] = "gemini"
            raw["fallback_used"] = True
            validated = IncidentAnalysisResponse(**raw)
            latency_ms = max(1, int((time.perf_counter() - start_gemini) * 1000))
            self.record_provider_success("gemini", latency_ms)
            return validated
        except Exception as exc:
            self.record_provider_failure("gemini")
            logger.warning("Secondary provider (gemini) failed: %s", type(exc).__name__)

        # 3. Rule-based Fallback Engine
        result = fallback_engine.analyze(request)
        self.last_successful_provider = "rule_based"
        return result

    def get_status(self) -> dict:
        config_present = {
            "groq": groq_provider.is_available(),
            "gemini": gemini_provider.is_available(),
        }
        return {
            "primary_provider": settings.AI_PRIMARY_PROVIDER,
            "fallback_provider": settings.AI_FALLBACK_PROVIDER,
            "primary_available": config_present["groq"],
            "fallback_available": config_present["gemini"],
            "configuration_present": config_present,
            "api_verified": dict(self.api_verified),
            "last_successful_api_request": self.last_successful_api_request,
            "last_failed_api_request": self.last_failed_api_request,
            "last_successful_provider": self.last_successful_provider,
            "provider_latency_ms": dict(self.provider_latency_ms),
            "rule_based_fallback_enabled": True,
        }


ai_orchestrator = AIOrchestrator()
