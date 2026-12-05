"""Comprehensive tests for Preliminary Corrections and Phases 5-8."""

import json
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

from app.config import settings
from app.models.execution import Approval, Execution
from app.models.incident import Incident
from app.models.ticket import Ticket
from app.models.verification import VerificationRecord
from app.schemas.incident import AIAnalysisResponse
from app.services.target_registry import demo_env


def test_preliminary_host_target_not_mapped_to_cpu001_and_severity_preserved(
    client, operator_headers
):
    # Reproduce Incident #6: host CPU incident with HIGH severity, AI suggests CPU-001 and LOW severity
    ai_resp = AIAnalysisResponse(
        category="PERFORMANCE",
        severity="LOW",
        confidence=0.88,
        root_cause="High host CPU",
        recommended_action="Mitigate CPU",
        runbook_id="CPU-001",
        risk_level="MEDIUM",
        requires_approval=False,
        provider="groq",
        model_used="openai/gpt-oss-20b",
        is_mock=False,
    )
    with patch(
        "app.services.incident_service.ai_integration_service.analyze_incident",
        new=AsyncMock(return_value=ai_resp),
    ):
        resp = client.post(
            "/api/incidents",
            json={
                "title": "High Host CPU",
                "description": "Host CPU at 92%",
                "source": "monitoring_service",
                "monitored_target": "host",
                "severity": "HIGH",
                "auto_analyze": True,
            },
            headers=operator_headers,
        )
        assert resp.status_code == 201
        inc = resp.json()["data"]
        # Host target must NOT be mapped to demo-worker CPU-001
        assert inc["recommended_runbook_id"] is None
        assert inc["status"] == "DIAGNOSED"
        # Authoritative HIGH severity preserved (not downgraded to LOW)
        assert inc["original_severity"] == "HIGH"
        assert inc["ai_severity"] == "LOW"
        assert inc["effective_severity"] == "HIGH"
        assert inc["severity"] == "HIGH"
        assert inc["analysis_model"] == "openai/gpt-oss-20b"

        tickets = client.get(f"/api/tickets?incident_id={inc['id']}", headers=operator_headers).json()["data"]
        assert tickets[0]["priority"] == "HIGH"


def test_seeded_records_cannot_execute(client, test_db, admin_headers):
    from seed import seed_demo_data

    db = test_db()
    try:
        seed_demo_data(db)
        seeded_approval = db.query(Approval).filter(Approval.is_seeded == 1).first()
        assert seeded_approval is not None
        app_id = seeded_approval.id
    finally:
        db.close()

    resp = client.post(f"/api/approvals/{app_id}/approve", json={}, headers=admin_headers)
    assert resp.status_code == 403


def test_phase5_disabled_and_kill_switch(client, operator_headers, monkeypatch):
    inc = client.post(
        "/api/incidents",
        json={
            "title": "Demo Cache Pressure",
            "description": "Cache full",
            "monitored_target": "demo-cache",
            "severity": "MEDIUM",
            "auto_analyze": False,
        },
        headers=operator_headers,
    ).json()["data"]

    monkeypatch.setattr(settings, "RECOVERY_MODE", "disabled")
    monkeypatch.setattr(settings, "USE_MOCK_EXECUTION", False)
    r1 = client.post(
        "/api/runbooks/execute",
        json={"incident_id": inc["id"], "runbook_id": "MEM-001", "parameters": {"target_service": "demo-cache"}},
        headers=operator_headers,
    )
    assert r1.status_code == 202
    assert r1.json()["data"]["execution_status"] == "FAILED"
    assert r1.json()["data"]["error_reason"] == "RECOVERY_DISABLED"

    monkeypatch.setattr(settings, "RECOVERY_MODE", "isolated_demo")
    monkeypatch.setattr(settings, "RECOVERY_KILL_SWITCH", True)
    r2 = client.post(
        "/api/runbooks/execute",
        json={"incident_id": inc["id"], "runbook_id": "MEM-001", "parameters": {"target_service": "demo-cache"}},
        headers=operator_headers,
    )
    assert r2.status_code == 202
    assert r2.json()["data"]["execution_status"] == "FAILED"
    assert r2.json()["data"]["error_reason"] == "KILL_SWITCH_ACTIVE"


def test_phase6_approval_snapshot_tampering_and_expiry(
    client, test_db, operator_headers, admin_headers
):
    inc = client.post(
        "/api/incidents",
        json={
            "title": "Demo Web Down",
            "description": "Web node failed",
            "monitored_target": "demo-web",
            "severity": "CRITICAL",
            "auto_analyze": False,
        },
        headers=operator_headers,
    ).json()["data"]

    exec_resp = client.post(
        "/api/runbooks/execute",
        json={"incident_id": inc["id"], "runbook_id": "SYS-001", "parameters": {"target_service": "demo-web"}},
        headers=operator_headers,
    ).json()["data"]
    app_id = client.get("/api/approvals?status=PENDING", headers=operator_headers).json()["data"][0]["id"]

    # Tamper with execution target after approval was created -> approval must invalidate (409)
    db = test_db()
    try:
        ex = db.query(Execution).filter(Execution.id == exec_resp["id"]).first()
        ex.target_id = "demo-api"
        db.commit()
    finally:
        db.close()

    tamper_resp = client.post(f"/api/approvals/{app_id}/approve", json={}, headers=admin_headers)
    assert tamper_resp.status_code == 409

    # Expired approval must be rejected
    db = test_db()
    try:
        app_obj = db.query(Approval).filter(Approval.id == app_id).first()
        app_obj.approval_status = "PENDING"
        app_obj.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.commit()
    finally:
        db.close()

    exp_resp = client.post(f"/api/approvals/{app_id}/approve", json={}, headers=admin_headers)
    assert exp_resp.status_code == 409


def test_end_to_end_isolated_demo_scenarios_a_b_d_e(
    client, test_db, operator_headers, admin_headers, monkeypatch
):
    demo_env.reset()
    monkeypatch.setattr(settings, "RECOVERY_MODE", "isolated_demo")
    monkeypatch.setattr(settings, "USE_MOCK_EXECUTION", False)
    monkeypatch.setattr(settings, "RECOVERY_KILL_SWITCH", False)

    # Scenario A: Approval-required isolated recovery (SYS-001 on demo-web) -> verified -> RESOLVED
    demo_env.inject_service_failure("demo-web")
    inc_a = client.post(
        "/api/incidents",
        json={
            "title": "Demo Web Unreachable",
            "description": "HTTP 503 on demo-web",
            "monitored_target": "demo-web",
            "severity": "CRITICAL",
            "auto_analyze": False,
        },
        headers=operator_headers,
    ).json()["data"]
    ex_a = client.post(
        "/api/runbooks/execute",
        json={"incident_id": inc_a["id"], "runbook_id": "SYS-001", "parameters": {"target_service": "demo-web"}},
        headers=operator_headers,
    ).json()["data"]
    assert ex_a["execution_status"] == "AWAITING_APPROVAL"

    app_a = [
        a for a in client.get("/api/approvals?status=PENDING", headers=operator_headers).json()["data"]
        if a["execution_id"] == ex_a["id"]
    ][0]
    assert client.post(f"/api/approvals/{app_a['id']}/approve", json={"comment": "Reviewed the isolated demo recovery"}, headers=admin_headers).status_code == 200

    inc_a_after = client.get(f"/api/incidents/{inc_a['id']}", headers=operator_headers).json()["data"]
    assert inc_a_after["status"] == "RESOLVED"
    tkt_a = client.get(f"/api/tickets?incident_id={inc_a['id']}", headers=operator_headers).json()["data"][0]
    assert tkt_a["status"] == "RESOLVED"

    # Scenario B: Low-risk isolated auto-recovery (MEM-001 on demo-cache) -> verified -> RESOLVED
    demo_env.inject_cache_pressure("demo-cache", 92.0)
    inc_b = client.post(
        "/api/incidents",
        json={
            "title": "Demo Cache Pressure",
            "description": "Cache at 92%",
            "monitored_target": "demo-cache",
            "severity": "MEDIUM",
            "auto_analyze": False,
        },
        headers=operator_headers,
    ).json()["data"]
    ex_b = client.post(
        "/api/runbooks/execute",
        json={"incident_id": inc_b["id"], "runbook_id": "MEM-001", "parameters": {"target_service": "demo-cache"}},
        headers=operator_headers,
    ).json()["data"]
    assert ex_b["execution_status"] == "SUCCESS"
    assert ex_b["verification_status"] == "VERIFIED_RECOVERY"
    assert client.get(f"/api/incidents/{inc_b['id']}", headers=operator_headers).json()["data"]["status"] == "RESOLVED"

    # Scenario D: Dry-run succeeds but does NOT fix cache -> SIMULATION_ONLY, incident NOT RESOLVED
    demo_env.inject_cache_pressure("demo-cache", 93.0)
    inc_d = client.post(
        "/api/incidents",
        json={
            "title": "Demo Cache Dry Run",
            "description": "Cache at 93%",
            "monitored_target": "demo-cache",
            "severity": "MEDIUM",
            "auto_analyze": False,
        },
        headers=operator_headers,
    ).json()["data"]
    ex_d = client.post(
        "/api/runbooks/execute",
        json={
            "incident_id": inc_d["id"],
            "runbook_id": "MEM-001",
            "parameters": {"target_service": "demo-cache", "dry_run": True},
        },
        headers=operator_headers,
    ).json()["data"]
    assert ex_d["execution_status"] == "SUCCESS"
    assert ex_d["verification_status"] == "SIMULATION_ONLY"
    assert client.get(f"/api/incidents/{inc_d['id']}", headers=operator_headers).json()["data"]["status"] == "AWAITING_VERIFICATION"

    # Scenario E: Unsafe host target rejected
    inc_e = client.post(
        "/api/incidents",
        json={
            "title": "Host CPU High",
            "description": "Host CPU 95%",
            "monitored_target": "host",
            "severity": "HIGH",
            "auto_analyze": False,
        },
        headers=operator_headers,
    ).json()["data"]
    bad_target = client.post(
        "/api/runbooks/execute",
        json={"incident_id": inc_e["id"], "runbook_id": "SYS-001", "target_id": "host"},
        headers=operator_headers,
    )
    assert bad_target.status_code == 422


def test_preliminary_negative_path_verification_failure_and_net_port_restriction(
    client, test_db, operator_headers, admin_headers, monkeypatch
):
    demo_env.reset()
    monkeypatch.setattr(settings, "RECOVERY_MODE", "isolated_demo")
    monkeypatch.setattr(settings, "USE_MOCK_EXECUTION", False)
    monkeypatch.setattr(settings, "RECOVERY_KILL_SWITCH", False)

    # 1. Execution succeeds, but target remains unhealthy -> verification MUST fail & incident/ticket stay unresolved
    demo_env.inject_service_failure("demo-web")
    inc = client.post(
        "/api/incidents",
        json={
            "title": "Demo Web Unhealthy",
            "description": "Service stays unhealthy after restart",
            "monitored_target": "demo-web",
            "severity": "CRITICAL",
            "auto_analyze": False,
        },
        headers=operator_headers,
    ).json()["data"]

    with patch("app.services.recovery_executor.demo_env.restart_service", return_value=True):
        ex = client.post(
            "/api/runbooks/execute",
            json={"incident_id": inc["id"], "runbook_id": "SYS-001", "parameters": {"target_service": "demo-web"}},
            headers=operator_headers,
        ).json()["data"]
        app_id = [
            a for a in client.get("/api/approvals?status=PENDING", headers=operator_headers).json()["data"]
            if a["execution_id"] == ex["id"]
        ][0]["id"]
        assert client.post(f"/api/approvals/{app_id}/approve", json={"comment": "Reviewed the isolated demo recovery"}, headers=admin_headers).status_code == 200

    inc_after = client.get(f"/api/incidents/{inc['id']}", headers=operator_headers).json()["data"]
    assert inc_after["status"] == "FAILED"
    assert inc_after["resolved_at"] is None
    tkt_after = client.get(f"/api/tickets?incident_id={inc['id']}", headers=operator_headers).json()["data"][0]
    assert tkt_after["status"] not in ("RESOLVED", "CLOSED")

    # 2. NET-001 rejects non-allowlisted port (e.g. 22)
    inc_net = client.post(
        "/api/incidents",
        json={
            "title": "Network Probe",
            "description": "Check demo-web",
            "monitored_target": "demo-web",
            "severity": "LOW",
            "auto_analyze": False,
        },
        headers=operator_headers,
    ).json()["data"]
    net_ex = client.post(
        "/api/runbooks/execute",
        json={"incident_id": inc_net["id"], "runbook_id": "NET-001", "parameters": {"target_host": "demo-web", "port": 22}},
        headers=operator_headers,
    ).json()["data"]
    assert net_ex["execution_status"] == "FAILED"
    assert net_ex["error_reason"] == "PORT_NOT_ALLOWLISTED"


def test_cpu001_and_db001_isolated_demo_recovery_and_verification(
    client, test_db, operator_headers, admin_headers, monkeypatch
):
    demo_env.reset()
    monkeypatch.setattr(settings, "RECOVERY_MODE", "isolated_demo")
    monkeypatch.setattr(settings, "USE_MOCK_EXECUTION", False)
    monkeypatch.setattr(settings, "RECOVERY_KILL_SWITCH", False)

    # 1. CPU-001 on demo-worker: approval-gated isolated mitigation + CPU verification -> RESOLVED
    demo_env.inject_worker_cpu("demo-worker", 96.0)
    inc_cpu = client.post(
        "/api/incidents",
        json={
            "title": "Demo Worker High CPU",
            "description": "Worker CPU at 96%",
            "monitored_target": "demo-worker",
            "severity": "MEDIUM",
            "auto_analyze": False,
        },
        headers=operator_headers,
    ).json()["data"]
    ex_cpu = client.post(
        "/api/runbooks/execute",
        json={"incident_id": inc_cpu["id"], "runbook_id": "CPU-001", "parameters": {"target_service": "demo-worker"}},
        headers=operator_headers,
    ).json()["data"]
    assert ex_cpu["execution_status"] == "AWAITING_APPROVAL"
    app_cpu_id = [
        a for a in client.get("/api/approvals?status=PENDING", headers=operator_headers).json()["data"]
        if a["execution_id"] == ex_cpu["id"]
    ][0]["id"]
    res_cpu = client.post(
        f"/api/approvals/{app_cpu_id}/approve",
        json={"comment": "Reviewed the isolated demo recovery"},
        headers=admin_headers,
    )
    assert res_cpu.status_code == 200
    assert res_cpu.json()["data"]["approval_status"] == "APPROVED"
    assert demo_env.worker_cpu_percent["demo-worker"] < 85.0
    assert client.get(f"/api/incidents/{inc_cpu['id']}", headers=operator_headers).json()["data"]["status"] == "RESOLVED"

    # Host target remains blocked for CPU-001
    bad_cpu = client.post(
        "/api/runbooks/execute",
        json={"incident_id": inc_cpu["id"], "runbook_id": "CPU-001", "parameters": {"target_service": "host"}},
        headers=operator_headers,
    )
    assert bad_cpu.status_code == 422

    # 2. DB-001 on demo-db: approval-gated isolated restart + readiness verification -> RESOLVED
    demo_env.inject_db_failure("demo-db")
    inc_db = client.post(
        "/api/incidents",
        json={
            "title": "Demo DB Down",
            "description": "Readiness probe failing",
            "monitored_target": "demo-db",
            "severity": "HIGH",
            "auto_analyze": False,
        },
        headers=operator_headers,
    ).json()["data"]
    ex_db = client.post(
        "/api/runbooks/execute",
        json={"incident_id": inc_db["id"], "runbook_id": "DB-001", "parameters": {"target_service": "demo-db"}},
        headers=operator_headers,
    ).json()["data"]
    assert ex_db["execution_status"] == "AWAITING_APPROVAL"
    app_db_id = [
        a for a in client.get("/api/approvals?status=PENDING", headers=operator_headers).json()["data"]
        if a["execution_id"] == ex_db["id"]
    ][0]["id"]
    res_db = client.post(
        f"/api/approvals/{app_db_id}/approve",
        json={"comment": "Reviewed the isolated demo recovery"},
        headers=admin_headers,
    )
    assert res_db.status_code == 200
    assert res_db.json()["data"]["approval_status"] == "APPROVED"
    assert demo_env.db_ready["demo-db"] is True
    assert client.get(f"/api/incidents/{inc_db['id']}", headers=operator_headers).json()["data"]["status"] == "RESOLVED"

    # 3. Negative path: DB-001 execution succeeds but DB stays unready -> verification FAILS
    demo_env.inject_db_failure("demo-db")
    inc_db_fail = client.post(
        "/api/incidents",
        json={
            "title": "Demo DB Still Down",
            "description": "DB remains unready after restart",
            "monitored_target": "demo-db",
            "severity": "HIGH",
            "auto_analyze": False,
        },
        headers=operator_headers,
    ).json()["data"]
    with patch("app.services.recovery_executor.demo_env.restart_db", return_value=True):
        ex_db_fail = client.post(
            "/api/runbooks/execute",
            json={"incident_id": inc_db_fail["id"], "runbook_id": "DB-001", "parameters": {"target_service": "demo-db"}},
            headers=operator_headers,
        ).json()["data"]
        app_fail_id = [
            a for a in client.get("/api/approvals?status=PENDING", headers=operator_headers).json()["data"]
            if a["execution_id"] == ex_db_fail["id"]
        ][0]["id"]
        assert client.post(
            f"/api/approvals/{app_fail_id}/approve",
            json={"comment": "Reviewed the isolated demo recovery"},
            headers=admin_headers,
        ).status_code == 200
    inc_db_after = client.get(f"/api/incidents/{inc_db_fail['id']}", headers=operator_headers).json()["data"]
    assert inc_db_after["status"] == "FAILED"
    assert inc_db_after["resolved_at"] is None
