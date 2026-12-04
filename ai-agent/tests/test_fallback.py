"""Tests for deterministic rule-based fallback engine."""

from app.schemas import IncidentAnalysisRequest
from app.services.fallback_engine import fallback_engine


def test_fallback_cpu_high():
    req = IncidentAnalysisRequest(
        incident_id=10,
        title="High Load",
        description="System slow",
        metrics={"cpu": 95},
    )
    res = fallback_engine.analyze(req)
    assert res.category == "PERFORMANCE"
    assert res.severity == "HIGH"
    assert res.runbook_id == "CPU-001"
    assert res.provider == "rule_based"
    assert res.fallback_used is True


def test_fallback_memory_critical():
    req = IncidentAnalysisRequest(
        incident_id=11,
        title="Memory Alert",
        description="RAM usage high",
        metrics={"memory": 97},
    )
    res = fallback_engine.analyze(req)
    assert res.category == "PERFORMANCE"
    assert res.severity == "CRITICAL"
    assert res.runbook_id == "MEMORY-001"


def test_fallback_unknown_incident():
    req = IncidentAnalysisRequest(
        incident_id=12,
        title="Strange UI glitch",
        description="Button alignment looks slightly off",
        logs="",
        metrics={"cpu": 10, "memory": 20},
    )
    res = fallback_engine.analyze(req)
    assert res.category == "UNKNOWN"
    assert res.runbook_id is None
    assert res.provider == "rule_based"
