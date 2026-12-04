"""Tests for Groq primary provider and fallback triggers."""

from unittest.mock import patch
from app.schemas import IncidentAnalysisRequest
from app.services.ai_orchestrator import ai_orchestrator


def _sample_request():
    return IncidentAnalysisRequest(
        incident_id=1,
        title="Database Connection Failure",
        description="Application cannot connect to database",
        logs="Connection refused on port 5432",
        metrics={"cpu": 45, "memory": 70},
    )


def _valid_ai_dict(runbook_id="DB-001"):
    return {
        "category": "DATABASE",
        "severity": "HIGH",
        "confidence": 0.92,
        "root_cause": "Database service is not responding",
        "evidence": ["Connection refused in logs"],
        "recommended_action": "Execute DB-001 recovery",
        "runbook_id": runbook_id,
        "risk_level": "HIGH",
        "requires_approval": True,
        "explanation": "Database port unreachable.",
    }


def test_groq_succeeds():
    with patch("app.services.ai_orchestrator.groq_provider.analyze", return_value=_valid_ai_dict()):
        with patch("app.services.ai_orchestrator.gemini_provider.analyze") as mock_gemini:
            res = ai_orchestrator.analyze(_sample_request())
            assert res.provider == "groq"
            assert res.fallback_used is False
            assert res.runbook_id == "DB-001"
            mock_gemini.assert_not_called()


def test_groq_rate_limit_triggers_gemini():
    with patch(
        "app.services.ai_orchestrator.groq_provider.analyze",
        side_effect=RuntimeError("429 Too Many Requests"),
    ):
        with patch(
            "app.services.ai_orchestrator.gemini_provider.analyze",
            return_value=_valid_ai_dict(),
        ):
            res = ai_orchestrator.analyze(_sample_request())
            assert res.provider == "gemini"
            assert res.fallback_used is True


def test_groq_timeout_triggers_gemini():
    with patch(
        "app.services.ai_orchestrator.groq_provider.analyze",
        side_effect=TimeoutError("Request timed out"),
    ):
        with patch(
            "app.services.ai_orchestrator.gemini_provider.analyze",
            return_value=_valid_ai_dict(),
        ):
            res = ai_orchestrator.analyze(_sample_request())
            assert res.provider == "gemini"
            assert res.fallback_used is True


def test_groq_malformed_json_triggers_gemini():
    with patch(
        "app.services.ai_orchestrator.groq_provider.analyze",
        side_effect=ValueError("Invalid JSON"),
    ):
        with patch(
            "app.services.ai_orchestrator.gemini_provider.analyze",
            return_value=_valid_ai_dict(),
        ):
            res = ai_orchestrator.analyze(_sample_request())
            assert res.provider == "gemini"
            assert res.fallback_used is True
