"""Tests for AI Provider Testing & Diagnostics System."""

import os
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas import IncidentAnalysisRequest
from app.services.ai_orchestrator import ai_orchestrator
from app.services.runbook_selector import runbook_selector

client = TestClient(app)


def _valid_ai_dict(runbook_id="DB-001"):
    return {
        "category": "DATABASE",
        "severity": "HIGH",
        "confidence": 0.91,
        "root_cause": "Database service unavailable",
        "evidence": ["Connection refused in logs"],
        "recommended_action": "Execute DB-001 recovery",
        "runbook_id": runbook_id,
        "risk_level": "HIGH",
        "requires_approval": True,
        "explanation": "Database health check failed.",
    }


def test_groq_ping_success():
    with patch("app.services.diagnostics_service.groq_provider.ping", return_value='{"status": "ok"}'):
        resp = client.post("/api/ai/test/groq")
        assert resp.status_code == 200
        body = resp.json()
        assert body["provider"] == "groq"
        assert body["success"] is True
        assert body["latency_ms"] >= 1


def test_gemini_ping_success():
    with patch("app.services.diagnostics_service.gemini_provider.ping", return_value='{"status": "ok"}'):
        resp = client.post("/api/ai/test/gemini")
        assert resp.status_code == 200
        body = resp.json()
        assert body["provider"] == "gemini"
        assert body["success"] is True
        assert body["latency_ms"] >= 1


def test_groq_timeout_and_gemini_timeout():
    with patch(
        "app.services.diagnostics_service.groq_provider.ping",
        side_effect=TimeoutError("Groq timed out"),
    ):
        g_resp = client.post("/api/ai/test/groq")
        assert g_resp.status_code == 200
        assert g_resp.json()["success"] is False
        assert "TimeoutError" in g_resp.json()["message"]

    with patch(
        "app.services.diagnostics_service.gemini_provider.ping",
        side_effect=TimeoutError("Gemini timed out"),
    ):
        gem_resp = client.post("/api/ai/test/gemini")
        assert gem_resp.status_code == 200
        assert gem_resp.json()["success"] is False
        assert "TimeoutError" in gem_resp.json()["message"]


def test_groq_rate_limit_triggers_failover():
    req = IncidentAnalysisRequest(
        incident_id=501,
        title="Database Connection Failure",
        description="Connection refused",
        logs="Connection refused",
        metrics={"cpu": 45, "memory": 70},
    )
    with patch(
        "app.services.ai_orchestrator.groq_provider.analyze",
        side_effect=RuntimeError("429 Rate limit exceeded"),
    ):
        with patch(
            "app.services.ai_orchestrator.gemini_provider.analyze",
            return_value=_valid_ai_dict(),
        ):
            res = ai_orchestrator.analyze(req)
            assert res.provider == "gemini"
            assert res.fallback_used is True


def test_failover_endpoint_with_mocked_groq_failure():
    with patch(
        "app.services.diagnostics_service.groq_provider.ping",
        return_value='{"status": "ok"}',
    ), patch(
        "app.services.ai_orchestrator.gemini_provider.analyze",
        return_value=_valid_ai_dict(),
    ):
        resp = client.post("/api/ai/test/failover")
        assert resp.status_code == 200
        body = resp.json()
        assert body["success"] is True
        assert body["results"]["groq"]["success"] is True
        assert body["results"]["failover"]["fallback_triggered"] is True
        assert body["results"]["failover"]["provider_used"] == "gemini"
        assert body["results"]["failover"]["schema_valid"] is True


def test_invalid_provider_response_falls_back():
    req = IncidentAnalysisRequest(
        incident_id=502,
        title="Database Connection Failure",
        description="Connection refused",
    )
    # Groq returns invalid schema (missing required fields / bad severity)
    with patch(
        "app.services.ai_orchestrator.groq_provider.analyze",
        return_value={"category": "NOT_A_CATEGORY"},
    ), patch(
        "app.services.ai_orchestrator.gemini_provider.analyze",
        return_value=_valid_ai_dict(),
    ):
        res = ai_orchestrator.analyze(req)
        assert res.provider == "gemini"
        assert res.fallback_used is True


def test_both_providers_failing_activates_rule_based():
    req = IncidentAnalysisRequest(
        incident_id=503,
        title="Database Connection Failure",
        description="Connection refused",
    )
    with patch(
        "app.services.ai_orchestrator.groq_provider.analyze",
        side_effect=RuntimeError("Groq failure"),
    ), patch(
        "app.services.ai_orchestrator.gemini_provider.analyze",
        side_effect=RuntimeError("Gemini failure"),
    ):
        res = ai_orchestrator.analyze(req)
        assert res.provider == "rule_based"
        assert res.fallback_used is True
        assert res.category == "DATABASE"


def test_invalid_runbook_response_rejected():
    enforced = runbook_selector.enforce_policy(
        {**_valid_ai_dict(runbook_id="EVIL-SHELL-999"), "requires_approval": False}
    )
    assert enforced["runbook_id"] is None
    assert enforced["requires_approval"] is True


def test_synthetic_incident_endpoint():
    with patch(
        "app.services.ai_orchestrator.groq_provider.analyze",
        return_value=_valid_ai_dict(),
    ):
        resp = client.post("/api/ai/test/incident")
        assert resp.status_code == 200
        body = resp.json()
        assert body["success"] is True
        checks = body["results"]["checks"]
        assert checks["category_is_database"] is True
        assert checks["runbook_exists_in_kb"] is True
        assert checks["runbook_executed"] is False


def test_status_never_marks_verified_solely_from_key():
    # Reset verification state and simulate keys present in config
    ai_orchestrator.api_verified = {"groq": False, "gemini": False}
    with patch("app.config.settings.GROQ_API_KEY", "gsk_fake_key"), patch(
        "app.config.settings.GEMINI_API_KEY", "AIza_fake_key"
    ):
        status_data = client.get("/api/ai/status").json()
        assert status_data["configuration_present"]["groq"] is True
        assert status_data["configuration_present"]["gemini"] is True
        assert status_data["api_verified"]["groq"] is False
        assert status_data["api_verified"]["gemini"] is False


def test_diagnostics_admin_token_protection():
    with patch("app.config.settings.ADMIN_DIAGNOSTICS_TOKEN", "secret-token-123"):
        denied = client.post("/api/ai/test/groq")
        assert denied.status_code == 403

        with patch("app.services.diagnostics_service.groq_provider.ping", return_value='{"status":"ok"}'):
            allowed = client.post(
                "/api/ai/test/groq",
                headers={"X-Admin-Token": "secret-token-123"},
            )
            assert allowed.status_code == 200


@pytest.mark.integration
@pytest.mark.skipif(
    os.getenv("RUN_LIVE_AI_TESTS", "false").lower() != "true",
    reason="Set RUN_LIVE_AI_TESTS=true to run real Groq/Gemini API integration tests",
)
def test_live_providers_integration():
    if os.getenv("GROQ_API_KEY"):
        resp = client.post("/api/ai/test/groq")
        assert resp.status_code == 200
        assert resp.json()["success"] is True
    if os.getenv("GEMINI_API_KEY"):
        resp = client.post("/api/ai/test/gemini")
        assert resp.status_code == 200
        assert resp.json()["success"] is True


def test_verify_configured_providers_updates_status():
    from app.services.diagnostics_service import diagnostics_service

    ai_orchestrator.api_verified = {"groq": False, "gemini": False}
    ai_orchestrator.provider_latency_ms = {"groq": None, "gemini": None}
    ai_orchestrator.last_successful_provider = None
    ai_orchestrator.last_successful_api_request = None
    ai_orchestrator.last_failed_api_request = None

    with patch("app.config.settings.GROQ_API_KEY", "gsk_fake_key"), patch(
        "app.config.settings.GEMINI_API_KEY", "AIza_fake_key"
    ), patch(
        "app.services.diagnostics_service.groq_provider.ping",
        return_value='{"status": "ok"}',
    ), patch(
        "app.services.diagnostics_service.gemini_provider.ping",
        return_value='{"status": "ok"}',
    ):
        results = diagnostics_service.verify_configured_providers()
        assert set(results.keys()) == {"groq", "gemini"}
        assert results["groq"].success is True
        assert results["gemini"].success is True

        status_data = client.get("/api/ai/status").json()
        assert status_data["api_verified"]["groq"] is True
        assert status_data["api_verified"]["gemini"] is True
        assert status_data["last_successful_provider"] == "groq"
        assert status_data["last_successful_api_request"] is not None
        assert status_data["last_failed_api_request"] is None
        assert status_data["provider_latency_ms"]["groq"] >= 1
        assert status_data["provider_latency_ms"]["gemini"] >= 1


def test_verify_configured_providers_handles_partial_failure():
    from app.services.diagnostics_service import diagnostics_service

    ai_orchestrator.api_verified = {"groq": False, "gemini": False}
    ai_orchestrator.provider_latency_ms = {"groq": None, "gemini": None}

    with patch("app.config.settings.GROQ_API_KEY", "gsk_fake_key"), patch(
        "app.config.settings.GEMINI_API_KEY", "AIza_fake_key"
    ), patch(
        "app.services.diagnostics_service.groq_provider.ping",
        return_value='{"status": "ok"}',
    ), patch(
        "app.services.diagnostics_service.gemini_provider.ping",
        side_effect=RuntimeError("Gemini 404"),
    ):
        results = diagnostics_service.verify_configured_providers()
        assert results["groq"].success is True
        assert results["gemini"].success is False

        status_data = client.get("/api/ai/status").json()
        assert status_data["api_verified"]["groq"] is True
        assert status_data["api_verified"]["gemini"] is False
        assert status_data["last_successful_provider"] == "groq"
