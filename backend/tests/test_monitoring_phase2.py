"""Phase 2 monitoring, threshold evaluation, deduplication, lifecycle, and accuracy evaluation tests."""

import asyncio
from unittest.mock import patch
import pytest

from app.models.execution import Execution
from app.models.incident import Incident
from app.models.ticket import Ticket
from app.services.monitoring_service import monitoring_service


def _obs(metric_name: str, value, source: str = "host", status: str = "ok"):
    return {
        "metric_name": metric_name,
        "observed_value": value,
        "unit": "%" if metric_name != "service_health" else "bool",
        "timestamp": "2026-12-05T00:00:00+00:00",
        "source": source,
        "status": status,
    }


def test_monitoring_endpoints_and_frontend_payload_compatibility(
    client, operator_headers, monitoring_headers
):
    assert client.get("/api/monitoring/status").status_code == 401
    status_resp = client.get("/api/monitoring/status", headers=monitoring_headers)
    assert status_resp.status_code == 200
    assert "thresholds" in status_resp.json()["data"]

    metrics_resp = client.get("/api/monitoring/metrics", headers=operator_headers)
    assert metrics_resp.status_code == 200
    metrics = metrics_resp.json()["data"]
    assert isinstance(metrics["observations"], list)
    assert any(o["metric_name"] == "cpu_usage_percent" for o in metrics["observations"])

    # Frontend MonitoringEventPayload format (event_type + message without title/description)
    fe_payload = {
        "source": "prod-web-01",
        "event_type": "cpu_spike",
        "metric_name": "cpu_usage_percent",
        "observed_value": 92.5,
        "threshold": 85.0,
        "severity": "HIGH",
        "message": "CPU utilization exceeded 85% threshold",
        "metrics": {"cpu_percent": 92.5},
    }
    ev1 = client.post("/api/monitoring/events", json=fe_payload, headers=monitoring_headers)
    assert ev1.status_code == 201
    inc1 = ev1.json()["data"]
    assert inc1["title"] == "Cpu Spike"

    # Repeated external event deduplicates into the same active incident
    ev2 = client.post("/api/monitoring/events", json=fe_payload, headers=monitoring_headers)
    assert ev2.status_code == 201
    inc2 = ev2.json()["data"]
    assert inc2["id"] == inc1["id"]
    assert inc2["occurrence_count"] == 2


def test_collection_failure_does_not_fabricate_metrics(test_db):
    db = test_db()
    try:
        with patch("app.services.monitoring_service.psutil.cpu_percent", side_effect=RuntimeError("sensor down")):
            snapshot = asyncio.run(monitoring_service.collect_metrics())
            assert snapshot["cpu_usage_percent"] is None
            assert snapshot["collection_status"] == "partial"
            res = asyncio.run(monitoring_service.process_observations(db, snapshot["observations"], dispatch_ai=False))
            assert res["created_incident_ids"] == []
            assert db.query(Incident).count() == 0
    finally:
        db.close()


def test_sustained_violation_dedup_escalation_recovery_and_no_auto_exec(test_db):
    db = test_db()
    try:
        # Single spike -> no incident created
        r1 = asyncio.run(monitoring_service.process_observations(db, [_obs("cpu_usage_percent", 80.0)], dispatch_ai=False))
        assert r1["created_incident_ids"] == []
        assert db.query(Incident).count() == 0

        # Normal sample resets streak
        asyncio.run(monitoring_service.process_observations(db, [_obs("cpu_usage_percent", 40.0)], dispatch_ai=False))

        # Two consecutive violations -> creates 1 incident + 1 ticket, no automatic execution
        asyncio.run(monitoring_service.process_observations(db, [_obs("cpu_usage_percent", 78.0)], dispatch_ai=False))
        r2 = asyncio.run(monitoring_service.process_observations(db, [_obs("cpu_usage_percent", 82.0)], dispatch_ai=False))
        assert len(r2["created_incident_ids"]) == 1
        inc_id = r2["created_incident_ids"][0]
        inc = db.query(Incident).filter(Incident.id == inc_id).first()
        assert inc.severity == "HIGH"
        assert db.query(Ticket).filter(Ticket.incident_id == inc_id).count() == 1
        assert db.query(Execution).count() == 0

        # Repeated critical violation deduplicates and escalates severity
        r3 = asyncio.run(monitoring_service.process_observations(db, [_obs("cpu_usage_percent", 96.0)], dispatch_ai=False))
        assert r3["created_incident_ids"] == []
        assert r3["deduplicated_incident_ids"] == [inc_id]
        db.refresh(inc)
        assert inc.occurrence_count == 2
        assert inc.severity == "CRITICAL"

        # Recovery below hysteresis records observation but NEVER marks incident RESOLVED
        r4 = asyncio.run(monitoring_service.process_observations(db, [_obs("cpu_usage_percent", 50.0)], dispatch_ai=False))
        assert "host:cpu_usage_percent" in r4["recovered_metrics"]
        db.refresh(inc)
        assert inc.status != "RESOLVED"
        assert inc.resolved_at is None
    finally:
        db.close()


def test_monitoring_lifecycle_start_stop_and_single_loop(monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "MONITORING_ENABLED", True)
    monkeypatch.setattr(settings, "MONITORING_INTERVAL_SECONDS", 60.0)

    async def _exercise():
        monitoring_service.start()
        first_task = monitoring_service._task
        assert first_task is not None
        monitoring_service.start()
        assert monitoring_service._task is first_task  # No duplicate loop
        await monitoring_service.stop()
        assert monitoring_service._task is None

    asyncio.run(_exercise())


def test_detection_accuracy_evaluation_suite(test_db):
    """
    Deterministic scenario-level evaluation across 11 labelled metric sequences.
    Measurement unit: per test scenario (11 scenarios total).
    """
    scenarios = [
        ("normal_operation", [_obs("cpu_usage_percent", 35.0), _obs("memory_usage_percent", 50.0)], False),
        ("short_cpu_spike", [_obs("cpu_usage_percent", 90.0), _obs("cpu_usage_percent", 45.0)], False),
        ("sustained_cpu_overload", [_obs("cpu_usage_percent", 88.0), _obs("cpu_usage_percent", 91.0)], True),
        ("memory_pressure", [_obs("memory_usage_percent", 86.0), _obs("memory_usage_percent", 89.0)], True),
        ("disk_threshold_violation", [_obs("disk_usage_percent", 92.0), _obs("disk_usage_percent", 93.0)], True),
        ("service_unavailability", [_obs("service_health", 0.0, source="demo-api"), _obs("service_health", 0.0, source="demo-api")], True),
        ("intermittent_service_failure", [_obs("service_health", 0.0, source="demo-web"), _obs("service_health", 1.0, source="demo-web")], False),
        ("repeated_alerts_dedup", [_obs("cpu_usage_percent", 88.0, source="node-a"), _obs("cpu_usage_percent", 89.0, source="node-a"), _obs("cpu_usage_percent", 92.0, source="node-a")], True),
        ("simultaneous_independent", [_obs("cpu_usage_percent", 88.0, source="node-b"), _obs("memory_usage_percent", 88.0, source="node-b"), _obs("cpu_usage_percent", 90.0, source="node-b"), _obs("memory_usage_percent", 90.0, source="node-b")], True),
        ("recovery_observation", [_obs("cpu_usage_percent", 55.0)], False),
        ("collection_failure", [_obs("cpu_usage_percent", None, status="error: RuntimeError")], False),
    ]

    tp = fp = tn = fn = 0
    duplicate_incidents = 0
    total_expected_positive = 0

    for name, sequence, expected_incident in scenarios:
        db = test_db()
        monitoring_service.reset_runtime_state()
        try:
            created = []
            for obs in sequence:
                res = asyncio.run(monitoring_service.process_observations(db, [obs], dispatch_ai=False))
                created.extend(res["created_incident_ids"])

            detected = len(created) > 0
            if expected_incident:
                total_expected_positive += 1
            if expected_incident and detected:
                tp += 1
            elif not expected_incident and detected:
                fp += 1
            elif not expected_incident and not detected:
                tn += 1
            else:
                fn += 1

            if name == "repeated_alerts_dedup" and len(created) > 1:
                duplicate_incidents += len(created) - 1
        finally:
            db.close()

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    duplicate_rate = duplicate_incidents / total_expected_positive if total_expected_positive else 0.0

    assert precision == 1.0
    assert recall == 1.0
    assert f1 == 1.0
    assert duplicate_rate == 0.0
