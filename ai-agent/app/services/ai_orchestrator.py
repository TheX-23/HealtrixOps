"""Dual-provider AI orchestrator: Groq -> Gemini -> Rule-based fallback."""

import json
import logging
import re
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


def sanitize_error(exc: Exception) -> str:
    """Return a concise, secret-free error description."""
    err_type = type(exc).__name__
    msg = str(exc)
    for secret in (settings.GROQ_API_KEY, settings.GEMINI_API_KEY, settings.ADMIN_DIAGNOSTICS_TOKEN):
        if secret and secret in msg:
            msg = msg.replace(secret, "[REDACTED]")
    if len(msg) > 180:
        msg = msg[:180] + "..."
    return f"{err_type}: {msg}" if msg else err_type


_SENSITIVE_PATTERNS = (
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._-]+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)((?:api[_-]?key|token|secret|password|passwd|pwd)\s*[=:]\s*)([^\s,;\"']+)"), r"\1[REDACTED]"),
    (re.compile(r"\b(gsk_[A-Za-z0-9]{10,}|AIza[A-Za-z0-9_-]{15,})\b"), "[REDACTED]"),
)


def sanitize_untrusted_text(text: str) -> str:
    """Redact credentials or secret patterns before sending incident text to external LLMs."""
    cleaned = text
    for pattern, repl in _SENSITIVE_PATTERNS:
        cleaned = pattern.sub(repl, cleaned)
    return cleaned


class AIOrchestrator:
    """Coordinates primary, secondary, and rule-based fallback analysis with telemetry."""

    def __init__(self) -> None:
        self.last_successful_provider: Optional[str] = None
        self.last_successful_api_request: Optional[str] = None
        self.last_failed_api_request: Optional[str] = None
        self.api_verified: Dict[str, bool] = {"groq": False, "gemini": False}
        self.provider_latency_ms: Dict[str, Optional[int]] = {"groq": None, "gemini": None}
        self.last_failure_reason: Dict[str, Optional[str]] = {"groq": None, "gemini": None}
        self.last_fallback_used: bool = False

    def record_provider_success(self, provider: str, latency_ms: int) -> None:
        self.last_successful_provider = provider
        self.last_successful_api_request = _now_iso()
        if provider in self.api_verified:
            self.api_verified[provider] = True
            self.provider_latency_ms[provider] = latency_ms
            self.last_failure_reason[provider] = None

    def record_provider_failure(self, provider: str, reason: Optional[str] = None) -> None:
        self.last_failed_api_request = _now_iso()
        if provider in self.api_verified:
            self.api_verified[provider] = False
            self.last_failure_reason[provider] = reason

    def _runbooks_summary(self) -> str:
        return json.dumps(runbook_selector.list_runbooks(), indent=2)

    def _sanitized_request(self, request: IncidentAnalysisRequest) -> IncidentAnalysisRequest:
        return IncidentAnalysisRequest(
            incident_id=request.incident_id,
            title=sanitize_untrusted_text(request.title),
            description=sanitize_untrusted_text(request.description),
            logs=sanitize_untrusted_text(request.logs or ""),
            metrics=request.metrics,
        )

    def analyze(self, request: IncidentAnalysisRequest) -> IncidentAnalysisResponse:
        runbooks_summary = self._runbooks_summary()
        safe_request = self._sanitized_request(request)
        deadline_start = time.perf_counter()

        # 1. Try Primary Provider (Groq)
        start_groq = time.perf_counter()
        try:
            raw = groq_provider.analyze(safe_request, runbooks_summary)
            raw = runbook_selector.enforce_policy(raw)
            latency_ms = max(1, int((time.perf_counter() - start_groq) * 1000))
            raw["provider"] = "groq"
            raw["model_used"] = settings.GROQ_MODEL
            raw["fallback_used"] = False
            raw["latency_ms"] = latency_ms
            raw["analyzed_at"] = _now_iso()
            validated = IncidentAnalysisResponse(**raw)
            self.record_provider_success("groq", latency_ms)
            self.last_fallback_used = False
            return validated
        except Exception as exc:
            err_msg = sanitize_error(exc)
            self.record_provider_failure("groq", err_msg)
            logger.warning("Primary provider (groq) failed: %s", err_msg)

        # 2. Try Secondary Provider (Gemini) if within overall analysis deadline
        elapsed = time.perf_counter() - deadline_start
        if elapsed < settings.AI_TOTAL_DEADLINE:
            start_gemini = time.perf_counter()
            try:
                raw = gemini_provider.analyze(safe_request, runbooks_summary)
                raw = runbook_selector.enforce_policy(raw)
                latency_ms = max(1, int((time.perf_counter() - start_gemini) * 1000))
                raw["provider"] = "gemini"
                raw["model_used"] = settings.GEMINI_MODEL
                raw["fallback_used"] = True
                raw["latency_ms"] = latency_ms
                raw["analyzed_at"] = _now_iso()
                validated = IncidentAnalysisResponse(**raw)
                self.record_provider_success("gemini", latency_ms)
                self.last_fallback_used = True
                return validated
            except Exception as exc:
                err_msg = sanitize_error(exc)
                self.record_provider_failure("gemini", err_msg)
                logger.warning("Secondary provider (gemini) failed: %s", err_msg)
        else:
            self.record_provider_failure("gemini", "Skipped: total analysis deadline exceeded")
            logger.warning("Skipping Gemini fallback because total analysis deadline was exceeded")

        # 3. Rule-based Fallback Engine
        start_rb = time.perf_counter()
        result = fallback_engine.analyze(safe_request)
        result.model_used = "deterministic-rules-v1"
        result.latency_ms = max(1, int((time.perf_counter() - start_rb) * 1000))
        result.analyzed_at = _now_iso()
        self.last_successful_provider = "rule_based"
        self.last_fallback_used = True
        return result

    def get_status(self) -> dict:
        config_present = {
            "groq": groq_provider.is_available(),
            "gemini": gemini_provider.is_available(),
        }
        return {
            "primary_provider": settings.AI_PRIMARY_PROVIDER,
            "fallback_provider": settings.AI_FALLBACK_PROVIDER,
            "primary_available": config_present.get(settings.AI_PRIMARY_PROVIDER, False),
            "fallback_available": config_present.get(settings.AI_FALLBACK_PROVIDER, False),
            "configuration_present": config_present,
            "api_verified": dict(self.api_verified),
            "last_successful_api_request": self.last_successful_api_request,
            "last_failed_api_request": self.last_failed_api_request,
            "last_successful_provider": self.last_successful_provider,
            "last_failure_reason": dict(self.last_failure_reason),
            "last_fallback_used": self.last_fallback_used,
            "provider_latency_ms": dict(self.provider_latency_ms),
            "rule_based_fallback_enabled": True,
        }


ai_orchestrator = AIOrchestrator()
