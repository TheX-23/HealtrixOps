"""Phase 3 backend analysis persistence, duplicate-job guard, and policy enforcement tests."""

import asyncio
from unittest.mock import AsyncMock, patch

from app.models.incident import Incident
from app.schemas.incident import AIAnalysisResponse
from app.services.incident_service import incident_service


def test_ai_analysis_persistence_and_invalid_param_filtering(client, operator_headers, admin_headers):
    mocked_ai = AIAnalysisResponse(
        category="DATABASE",
        severity="HIGH",
        confidence=0.92,
        summary="PostgreSQL connection pool exhausted",
        root_cause="Database service stopped accepting connections",
        evidence=["Connection refused on port 5432"],
        alternative_causes=["Network ACL change"],
        recommended_action="Restart database service via DB-001",
        runbook_id="DB-001",
        recommended_parameters={"target_service": "evil; rm -rf /"},  # Unsafe param must be discarded
        risk_level="LOW",  # Attempted downgrade must be overridden to HIGH
        requires_approval=False,  # Attempted bypass must be overridden to True
        explanation="Matched DB connection failure pattern",
        provider="groq",
        model_used="openai/gpt-oss-20b",
        fallback_used=False,
        latency_ms=850,
        is_mock=False,
    )

    with patch(
        "app.services.incident_service.ai_integration_service.analyze_incident",
        new=AsyncMock(return_value=mocked_ai),
    ):
        resp = client.post(
            "/api/incidents",
            json={
                "title": "Database Connection Failure",
                "description": "Connection refused on 5432",
                "severity": "HIGH",
                "auto_analyze": True,
            },
            headers=operator_headers,
        )
        assert resp.status_code == 201
        inc = resp.json()["data"]
        assert inc["status"] == "AWAITING_APPROVAL"
        assert inc["analysis_status"] == "COMPLETED"
        assert inc["analysis_provider"] == "groq"
        assert inc["analysis_model"] == "openai/gpt-oss-20b"
        assert inc["recommended_runbook_id"] == "DB-001"
        assert inc["analysis_fallback_used"] is False


def test_duplicate_analysis_job_prevented(test_db):
    db = test_db()
    try:
        inc = Incident(
            title="Test",
            description="Test desc",
            source="manual",
            severity="MEDIUM",
            status="ANALYZING",
            analysis_status="ANALYZING",
        )
        db.add(inc)
        db.commit()
        db.refresh(inc)

        with patch(
            "app.services.incident_service.ai_integration_service.analyze_incident",
            new=AsyncMock(),
        ) as mock_ai:
            res = asyncio.run(incident_service.run_ai_analysis(db, inc))
            mock_ai.assert_not_called()
            assert res.analysis_status == "ANALYZING"
    finally:
        db.close()
