"""Diagnostics and live health verification service for Groq, Gemini, and failover."""

from concurrent.futures import ThreadPoolExecutor
import logging
import time
from datetime import datetime, timezone
from typing import Any, Dict
from unittest.mock import patch

from app.config import settings
from app.providers.gemini_provider import gemini_provider
from app.providers.groq_provider import groq_provider
from app.schemas import IncidentAnalysisRequest, IncidentAnalysisResponse, ProviderTestResult
from app.services.ai_orchestrator import ai_orchestrator, sanitize_error
from app.services.runbook_selector import runbook_selector

logger = logging.getLogger("healtrixops.ai.diagnostics")

SYNTHETIC_INCIDENT = IncidentAnalysisRequest(
    incident_id=999,
    title="Database Connection Failure",
    description="The application cannot connect to its database",
    logs="Connection refused: database service unavailable",
    metrics={"cpu": 45, "memory": 70},
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class DiagnosticsService:
    """Runs isolated provider pings, failover simulations, and synthetic incident checks."""

    def test_provider(self, provider_name: str) -> ProviderTestResult:
        tested_at = _now_iso()
        start = time.perf_counter()

        if provider_name == "groq":
            model = settings.GROQ_MODEL
            ping_fn = groq_provider.ping
        elif provider_name == "gemini":
            model = settings.GEMINI_MODEL
            ping_fn = gemini_provider.ping
        else:
            raise ValueError(f"Unsupported provider: {provider_name}")

        try:
            ping_fn()
            latency_ms = max(1, int((time.perf_counter() - start) * 1000))
            ai_orchestrator.record_provider_success(provider_name, latency_ms)
            return ProviderTestResult(
                provider=provider_name,
                success=True,
                model=model,
                latency_ms=latency_ms,
                message="AI provider responded successfully",
                tested_at=tested_at,
            )
        except Exception as exc:
            latency_ms = max(1, int((time.perf_counter() - start) * 1000))
            ai_orchestrator.record_provider_failure(provider_name)
            return ProviderTestResult(
                provider=provider_name,
                success=False,
                model=model,
                latency_ms=latency_ms,
                message=f"Provider check failed ({sanitize_error(exc)})",
                tested_at=tested_at,
            )

    def test_failover(self) -> Dict[str, Any]:
        """
        1. Attempt an actual request through Groq.
        2. Simulate a Groq failure via mock without altering config.
        3. Verify orchestrator automatically routes to Gemini and returns a valid schema.
        """
        groq_live = self.test_provider("groq")
        # Preserve real Groq verification state; the simulated failure below is synthetic.
        prev_groq_verified = ai_orchestrator.api_verified.get("groq", False)
        prev_last_failed = ai_orchestrator.last_failed_api_request

        start = time.perf_counter()
        try:
            with patch.object(
                groq_provider,
                "analyze",
                side_effect=RuntimeError("Simulated Groq failure for failover diagnostics"),
            ):
                failover_response = ai_orchestrator.analyze(SYNTHETIC_INCIDENT)
        finally:
            ai_orchestrator.api_verified["groq"] = prev_groq_verified
            ai_orchestrator.last_failed_api_request = prev_last_failed
        failover_latency_ms = max(1, int((time.perf_counter() - start) * 1000))

        # Validate schema explicitly
        validated = IncidentAnalysisResponse.model_validate(failover_response.model_dump())
        gemini_succeeded = validated.provider == "gemini" and validated.fallback_used is True

        return {
            "success": gemini_succeeded,
            "results": {
                "groq": groq_live.model_dump(),
                "failover": {
                    "success": gemini_succeeded,
                    "fallback_triggered": validated.fallback_used,
                    "provider_used": validated.provider,
                    "schema_valid": True,
                    "latency_ms": failover_latency_ms,
                },
            },
        }

    def test_synthetic_incident(self) -> Dict[str, Any]:
        """Run end-to-end AI analysis on the predefined synthetic incident without executing runbooks."""
        start = time.perf_counter()
        analysis = ai_orchestrator.analyze(SYNTHETIC_INCIDENT)
        latency_ms = max(1, int((time.perf_counter() - start) * 1000))

        valid_severities = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
        valid_risks = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}

        checks = {
            "category_is_database": analysis.category == "DATABASE",
            "severity_valid": analysis.severity in valid_severities,
            "root_cause_provided": bool(analysis.root_cause and len(analysis.root_cause.strip()) >= 3),
            "confidence_in_range": 0.0 <= analysis.confidence <= 1.0,
            "runbook_exists_in_kb": runbook_selector.is_valid_runbook(analysis.runbook_id),
            "risk_and_approval_valid": (
                analysis.risk_level in valid_risks and isinstance(analysis.requires_approval, bool)
            ),
            "runbook_executed": False,
        }
        all_passed = all(
            v for k, v in checks.items() if k != "runbook_executed"
        )

        return {
            "success": all_passed,
            "results": {
                "checks": checks,
                "latency_ms": latency_ms,
                "provider_used": analysis.provider,
                "fallback_used": analysis.fallback_used,
                "analysis": analysis.model_dump(),
            },
        }

    def verify_configured_providers(self) -> Dict[str, ProviderTestResult]:
        """Verify configured LLM providers on startup so /api/ai/status reflects live health."""
        providers = []
        if groq_provider.is_available():
            providers.append("groq")
        if gemini_provider.is_available():
            providers.append("gemini")

        if not providers:
            logger.info("No LLM provider API keys configured; skipping startup verification")
            return {}

        results: Dict[str, ProviderTestResult] = {}
        with ThreadPoolExecutor(max_workers=len(providers)) as executor:
            futures = {name: executor.submit(self.test_provider, name) for name in providers}
            for name, future in futures.items():
                result = future.result()
                results[name] = result
                if result.success:
                    logger.info(
                        "Startup provider verified: %s (%s, %dms)",
                        name,
                        result.model,
                        result.latency_ms,
                    )
                else:
                    logger.warning(
                        "Startup provider check failed: %s (%s) - %s",
                        name,
                        result.model,
                        result.message,
                    )

        primary = settings.AI_PRIMARY_PROVIDER
        if primary in results and results[primary].success:
            ai_orchestrator.last_successful_provider = primary

        return results


diagnostics_service = DiagnosticsService()
