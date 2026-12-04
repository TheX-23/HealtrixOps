"""Tests for runbook policy enforcement, FastAPI endpoints, and missing keys."""

from unittest.mock import patch
from fastapi.testclient import TestClient

from app.main import app
from app.schemas import IncidentAnalysisRequest
from app.services.ai_orchestrator import ai_orchestrator
from app.services.runbook_selector import runbook_selector

client = TestClient(app)


def test_invalid_runbook_identifier_rejected():
    raw = {
        "category": "SERVER",
        "severity": "CRITICAL",
        "confidence": 0.9,
        "root_cause": "Server down",
        "evidence": ["timeout"],
        "recommended_action": "Run rm -rf",
        "runbook_id": "FAKE-999",
        "risk_level": "LOW",
        "requires_approval": False,
        "explanation": "Test",
    }
    enforced = runbook_selector.enforce_policy(raw)
    assert enforced["runbook_id"] is None
    assert enforced["requires_approval"] is True


def test_high_risk_runbook_forces_approval():
    raw = {
        "category": "DATABASE",
        "severity": "HIGH",
        "confidence": 0.9,
        "root_cause": "DB down",
        "evidence": ["Connection refused"],
        "recommended_action": "Restart DB",
        "runbook_id": "DB-001",
        "risk_level": "LOW",
        "requires_approval": False,
        "explanation": "Test",
    }
    enforced = runbook_selector.enforce_policy(raw)
    assert enforced["runbook_id"] == "DB-001"
    assert enforced["risk_level"] == "HIGH"
    assert enforced["requires_approval"] is True


def test_missing_api_keys_graceful_fallback():
    req = IncidentAnalysisRequest(
        incident_id=99,
        title="Server Down",
        description="Server unavailable and health check failed",
    )
    # With no API keys configured, orchestrator should cleanly fall back to rule_based
    with patch("app.config.settings.GROQ_API_KEY", ""), patch(
        "app.config.settings.GEMINI_API_KEY", ""
    ):
        res = ai_orchestrator.analyze(req)
        assert res.provider == "rule_based"
        assert res.category == "SERVER"
        assert res.runbook_id == "SERVER-001"


def test_api_analyze_and_status_endpoints():
    status_resp = client.get("/api/ai/status")
    assert status_resp.status_code == 200
    status_data = status_resp.json()
    assert status_data["primary_provider"] == "groq"
    assert status_data["fallback_provider"] == "gemini"
    assert status_data["rule_based_fallback_enabled"] is True

    analyze_resp = client.post(
        "/api/ai/analyze",
        json={
            "incident_id": 1,
            "title": "Database Connection Failure",
            "description": "Application cannot connect to database",
            "logs": "Connection refused",
            "metrics": {"cpu": 45, "memory": 70},
        },
    )
    assert analyze_resp.status_code == 200
    body = analyze_resp.json()
    assert body["category"] == "DATABASE"
    assert body["runbook_id"] == "DB-001"
    assert body["requires_approval"] is True
