"""Tests for Gemini fallback and rule-based takeover."""

from unittest.mock import patch
from app.schemas import IncidentAnalysisRequest
from app.services.ai_orchestrator import ai_orchestrator


def test_both_providers_fail_activates_rule_based():
    req = IncidentAnalysisRequest(
        incident_id=2,
        title="High CPU Usage",
        description="CPU utilization above 90%",
        logs="Worker thread at 96% CPU",
        metrics={"cpu": 96, "memory": 60},
    )
    with patch(
        "app.services.ai_orchestrator.groq_provider.analyze",
        side_effect=RuntimeError("Groq down"),
    ):
        with patch(
            "app.services.ai_orchestrator.gemini_provider.analyze",
            side_effect=RuntimeError("Gemini down"),
        ):
            res = ai_orchestrator.analyze(req)
            assert res.provider == "rule_based"
            assert res.fallback_used is True
            assert res.category == "PERFORMANCE"
            assert res.runbook_id == "CPU-001"
