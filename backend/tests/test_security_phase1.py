"""Phase 1.1 security, authorization, WebSocket, token hardening, state-machine, parameter-validation, and audit tests."""

import logging
from unittest.mock import AsyncMock, patch
import pytest
from starlette.websockets import WebSocketDisconnect

from app.auth import validate_auth_configuration
from app.config import settings
from app.schemas.incident import AIAnalysisResponse


def test_unauthenticated_get_requests_and_public_health(client):
    # Minimal public health check remains accessible without exposing records or secrets
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["data"]["status"] == "healthy"
    assert "ADMIN_API_TOKEN" not in health.text

    # Auth login/session endpoints validate credentials and restrict interactive login to admin/operator
    assert client.post("/api/auth/login").status_code == 401
    assert client.post("/api/auth/login", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert client.post("/api/auth/login", headers={"Authorization": "Bearer test-monitoring-token"}).status_code == 403
    assert client.post("/api/auth/login", headers={"Authorization": "Bearer test-executor-token"}).status_code == 403
    login_ok = client.post("/api/auth/login", headers={"Authorization": "Bearer test-operator-token"})
    assert login_ok.status_code == 200
    assert login_ok.json()["data"] == {"actor": "operator", "role": "operator"}

    protected_gets = [
        "/api/incidents",
        "/api/incidents/1",
        "/api/incidents/1/audit-logs",
        "/api/tickets",
        "/api/tickets/1",
        "/api/executions",
        "/api/executions/1",
        "/api/approvals",
        "/api/runbooks",
        "/api/runbooks/MEM-001",
        "/api/monitoring/metrics",
        "/api/analytics/overview",
        "/api/analytics/trends",
        "/api/ai/status",
        "/api/audit-logs",
    ]
    for path in protected_gets:
        assert client.get(path).status_code == 401, f"Expected 401 for unauthenticated GET {path}"


def test_unauthenticated_mutations_are_rejected(client):
    assert client.post("/api/incidents", json={"title": "Test", "description": "Desc"}).status_code == 401
    assert client.patch("/api/incidents/1", json={"severity": "HIGH"}).status_code == 401
    assert client.delete("/api/incidents/1").status_code == 401
    assert client.post("/api/tickets", json={"incident_id": 1, "title": "T", "description": "D"}).status_code == 401
    assert client.patch("/api/tickets/1", json={"priority": "HIGH"}).status_code == 401
    assert client.post("/api/approvals/1/approve", json={}).status_code == 401
    assert client.post("/api/approvals/1/reject", json={}).status_code == 401
    assert client.post("/api/runbooks/execute", json={"incident_id": 1, "runbook_id": "MEM-001"}).status_code == 401
    assert client.post("/api/executions", json={"incident_id": 1, "runbook_id": "MEM-001"}).status_code == 401
    assert client.patch("/api/executions/1", json={"execution_status": "RUNNING"}).status_code == 401
    assert client.post("/api/monitoring/events", json={"title": "Alert", "description": "High CPU"}).status_code == 401
    assert client.post("/api/ai/test/groq").status_code == 401


def test_role_based_read_write_and_forged_actor_protection(
    client, operator_headers, monitoring_headers, executor_headers, admin_headers
):
    # Operator creates incident; forged actor/requested_by must be ignored
    inc = client.post(
        "/api/incidents",
        json={
            "title": "Server Down",
            "description": "Web node unreachable",
            "monitored_target": "demo-web",
            "severity": "HIGH",
            "auto_analyze": True,
        },
        headers=operator_headers,
    ).json()["data"]
    approval_id = client.get("/api/approvals?status=PENDING", headers=operator_headers).json()["data"][0]["id"]

    # Monitoring can read metrics and post monitoring events, but cannot read incidents or audit logs
    assert client.get("/api/monitoring/metrics", headers=monitoring_headers).status_code == 200
    assert client.get("/api/incidents", headers=monitoring_headers).status_code == 403
    assert client.get("/api/audit-logs", headers=monitoring_headers).status_code == 403

    # Executor cannot read incidents, approve, or read audit logs
    assert client.get("/api/incidents", headers=executor_headers).status_code == 403
    assert client.get("/api/audit-logs", headers=executor_headers).status_code == 403

    # Operator cannot approve, delete incidents, send execution callbacks, run AI diagnostics, or read audit logs
    assert client.post(f"/api/approvals/{approval_id}/approve", json={"actor": "forged_admin"}, headers=operator_headers).status_code == 403
    assert client.post(f"/api/approvals/{approval_id}/approve", json={}, headers=monitoring_headers).status_code == 403
    assert client.delete(f"/api/incidents/{inc['id']}", headers=operator_headers).status_code == 403
    assert client.patch("/api/executions/1", json={"execution_status": "RUNNING"}, headers=operator_headers).status_code == 403
    assert client.post("/api/ai/test/groq", headers=operator_headers).status_code == 403
    assert client.get("/api/audit-logs", headers=operator_headers).status_code == 403
    assert client.get(f"/api/incidents/{inc['id']}/audit-logs", headers=operator_headers).status_code == 403

    # Admin approves with forged payload.actor -> server records authenticated 'admin'
    approve_resp = client.post(
        f"/api/approvals/{approval_id}/approve",
        json={"actor": "forged_actor_name", "comment": "Reviewed target and impact"},
        headers=admin_headers,
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["data"]["approved_by"] == "admin"

    logs = client.get(f"/api/incidents/{inc['id']}/audit-logs", headers=admin_headers).json()["data"]
    approval_logs = [l for l in logs if l["action"] == "APPROVAL_GRANTED"]
    assert approval_logs and approval_logs[0]["actor"] == "admin"

    # Forged requested_by on execution registration is ignored in audit log
    exec_reg = client.post(
        "/api/executions",
        json={
            "incident_id": inc["id"],
            "runbook_id": "MEM-001",
            "parameters": {"target_service": "demo-cache"},
            "requested_by": "spoofed_root",
        },
        headers=operator_headers,
    )
    assert exec_reg.status_code == 201
    logs_after = client.get(f"/api/incidents/{inc['id']}/audit-logs", headers=admin_headers).json()["data"]
    reg_logs = [l for l in logs_after if l["action"] == "EXECUTION_REGISTERED"]
    assert reg_logs and reg_logs[0]["actor"] == "operator"


def test_websocket_authentication(client, operator_headers, monitoring_headers):
    # Query-string token must be rejected so tokens never appear in URLs/logs
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect("/ws/incidents?token=test-operator-token"):
            pass
    assert exc_info.value.code == 1008

    # Invalid header token rejected before accept
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect("/ws/incidents", headers={"Authorization": "Bearer wrong-token"}):
            pass
    assert exc_info.value.code == 1008

    # Unauthorized role (monitoring) rejected on WebSocket
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect("/ws/incidents", headers=monitoring_headers):
            pass
    assert exc_info.value.code == 1008

    # Browser-compatible first-message auth handshake: invalid token fails safely
    with client.websocket_connect("/ws/incidents") as ws:
        ws.send_json({"type": "auth", "token": "bad-token"})
        err_msg = ws.receive_json()
        assert err_msg["event"] == "auth_error"
        with pytest.raises(WebSocketDisconnect) as exc_info:
            ws.receive_text()
        assert exc_info.value.code == 1008

    # Browser-compatible first-message auth handshake: valid operator token succeeds
    with client.websocket_connect("/ws/incidents") as ws:
        ws.send_json({"type": "auth", "token": "test-operator-token"})
        ok_msg = ws.receive_json()
        assert ok_msg["event"] == "auth_ok"
        assert ok_msg["data"]["role"] == "operator"
        ws.send_text("ping")

    # Header-authenticated WebSocket succeeds
    with client.websocket_connect("/ws/incidents", headers=operator_headers) as ws:
        ws.send_text("ping")


def test_token_hardening_and_non_disclosure(client, caplog):
    # Duplicate tokens across roles must fail closed
    with patch.object(settings, "OPERATOR_API_TOKEN", settings.ADMIN_API_TOKEN):
        with pytest.raises(RuntimeError, match="duplicate"):
            validate_auth_configuration()
        resp = client.get("/api/incidents", headers={"Authorization": f"Bearer {settings.ADMIN_API_TOKEN}"})
        assert resp.status_code == 503
        assert settings.ADMIN_API_TOKEN not in resp.text

    # Missing ADMIN_API_TOKEN must fail closed
    with patch.object(settings, "ADMIN_API_TOKEN", ""):
        with pytest.raises(RuntimeError, match="ADMIN_API_TOKEN"):
            validate_auth_configuration()
        resp = client.get("/api/incidents", headers={"Authorization": "Bearer test-operator-token"})
        assert resp.status_code == 503

    # Insecure placeholder token rejected outside development/test mode
    with patch.object(settings, "APP_ENV", "production"), patch.object(
        settings, "ADMIN_API_TOKEN", "change-me-admin-token"
    ):
        with pytest.raises(RuntimeError, match="insecure"):
            validate_auth_configuration()

    # Invalid token never echoed in responses or logs
    bad_secret = "super-secret-invalid-probe-token-999"
    with caplog.at_level(logging.DEBUG):
        resp = client.get("/api/incidents", headers={"Authorization": f"Bearer {bad_secret}"})
    assert resp.status_code == 401
    assert bad_secret not in resp.text
    assert settings.ADMIN_API_TOKEN not in resp.text
    assert bad_secret not in caplog.text
    assert settings.ADMIN_API_TOKEN not in caplog.text


def test_execution_incident_and_ticket_state_machines(
    client, operator_headers, admin_headers, executor_headers
):
    inc = client.post(
        "/api/incidents",
        json={
            "title": "Memory Cache Pressure",
            "description": "Cache full",
            "severity": "MEDIUM",
            "auto_analyze": False,
        },
        headers=operator_headers,
    ).json()["data"]
    ticket_id = client.get(f"/api/tickets?incident_id={inc['id']}", headers=operator_headers).json()["data"][0]["id"]

    # Cannot mark incident RESOLVED directly via PATCH
    assert client.patch(
        f"/api/incidents/{inc['id']}",
        json={"status": "RESOLVED"},
        headers=operator_headers,
    ).status_code == 403

    # Cannot resolve or close ticket before incident recovery
    assert client.patch(
        f"/api/tickets/{ticket_id}",
        json={"status": "RESOLVED"},
        headers=operator_headers,
    ).status_code == 409
    assert client.patch(
        f"/api/tickets/{ticket_id}",
        json={"status": "CLOSED"},
        headers=operator_headers,
    ).status_code == 409

    # Register PENDING execution -> cannot jump directly to SUCCESS
    reg = client.post(
        "/api/executions",
        json={
            "incident_id": inc["id"],
            "runbook_id": "MEM-001",
            "parameters": {"target_service": "demo-cache"},
        },
        headers=operator_headers,
    ).json()["data"]
    assert client.patch(
        f"/api/executions/{reg['id']}",
        json={"execution_status": "SUCCESS"},
        headers=executor_headers,
    ).status_code == 409

    # Transition PENDING -> RUNNING -> duplicate RUNNING rejected -> SUCCESS -> replay/terminal edit rejected
    assert client.patch(
        f"/api/executions/{reg['id']}",
        json={"execution_status": "RUNNING"},
        headers=executor_headers,
    ).status_code == 200
    assert client.patch(
        f"/api/executions/{reg['id']}",
        json={"execution_status": "RUNNING"},
        headers=executor_headers,
    ).status_code == 409
    assert client.patch(
        f"/api/executions/{reg['id']}",
        json={"execution_status": "SUCCESS", "output": "Done"},
        headers=executor_headers,
    ).status_code == 200
    assert client.patch(
        f"/api/executions/{reg['id']}",
        json={"execution_status": "FAILED"},
        headers=executor_headers,
    ).status_code == 409

    # Execution SUCCESS without verification leaves incident in AWAITING_VERIFICATION, NOT RESOLVED
    inc_after = client.get(f"/api/incidents/{inc['id']}", headers=operator_headers).json()["data"]
    assert inc_after["status"] == "AWAITING_VERIFICATION"
    assert inc_after["resolved_at"] is None
    ticket_after = client.get(f"/api/tickets/{ticket_id}", headers=operator_headers).json()["data"]
    assert ticket_after["status"] not in ("RESOLVED", "CLOSED")

    # Approval bypass & rejected execution cannot be rewritten to SUCCESS
    high_exec = client.post(
        "/api/runbooks/execute",
        json={
            "incident_id": inc["id"],
            "runbook_id": "SYS-001",
            "parameters": {"target_service": "demo-web"},
        },
        headers=operator_headers,
    ).json()["data"]
    assert client.patch(
        f"/api/executions/{high_exec['id']}",
        json={"execution_status": "RUNNING"},
        headers=executor_headers,
    ).status_code == 403

    pending_approval = [
        a for a in client.get("/api/approvals?status=PENDING", headers=operator_headers).json()["data"]
        if a["execution_id"] == high_exec["id"]
    ][0]
    assert client.post(
        f"/api/approvals/{pending_approval['id']}/reject",
        json={"comment": "Action rejected during policy review"},
        headers=admin_headers,
    ).status_code == 200
    assert client.patch(
        f"/api/executions/{high_exec['id']}",
        json={"execution_status": "SUCCESS"},
        headers=executor_headers,
    ).status_code == 409


def test_runbook_parameter_validation_and_ai_policy_enforcement(client, operator_headers):
    inc = client.post(
        "/api/incidents",
        json={
            "title": "High CPU Spike",
            "description": "Worker CPU at 95%",
            "severity": "HIGH",
            "auto_analyze": False,
        },
        headers=operator_headers,
    ).json()["data"]

    # Unknown parameter rejected
    assert client.post(
        "/api/runbooks/execute",
        json={"incident_id": inc["id"], "runbook_id": "MEM-001", "parameters": {"cmd": "rm -rf /"}},
        headers=operator_headers,
    ).status_code == 422

    # Disallowed target_service / shell injection rejected
    assert client.post(
        "/api/runbooks/execute",
        json={
            "incident_id": inc["id"],
            "runbook_id": "MEM-001",
            "parameters": {"target_service": "demo-cache; id"},
        },
        headers=operator_headers,
    ).status_code == 422

    # Wrong parameter type rejected (bool is not valid integer/number)
    assert client.post(
        "/api/runbooks/execute",
        json={
            "incident_id": inc["id"],
            "runbook_id": "CPU-001",
            "parameters": {"max_cpu_threshold": True},
        },
        headers=operator_headers,
    ).status_code == 422

    # Valid mock execution succeeds but must NOT resolve incident
    ok_resp = client.post(
        "/api/runbooks/execute",
        json={
            "incident_id": inc["id"],
            "runbook_id": "MEM-001",
            "parameters": {"target_service": "demo-cache", "dry_run": True},
        },
        headers=operator_headers,
    )
    assert ok_resp.status_code == 202
    assert ok_resp.json()["data"]["execution_status"] == "SUCCESS"
    inc_state = client.get(f"/api/incidents/{inc['id']}", headers=operator_headers).json()["data"]
    assert inc_state["status"] == "AWAITING_VERIFICATION"

    # AI cannot downgrade approval policy for CPU-001
    downgraded_ai = AIAnalysisResponse(
        category="COMPUTE",
        severity="HIGH",
        root_cause="Runaway worker",
        recommended_action="Mitigate CPU",
        runbook_id="CPU-001",
        risk_level="LOW",
        requires_approval=False,
        is_mock=False,
    )
    with patch(
        "app.services.incident_service.ai_integration_service.analyze_incident",
        new=AsyncMock(return_value=downgraded_ai),
    ):
        ai_inc = client.post(
            "/api/incidents",
            json={
                "title": "CPU Saturation",
                "description": "CPU > 95%",
                "severity": "HIGH",
                "auto_analyze": True,
            },
            headers=operator_headers,
        ).json()["data"]
        assert ai_inc["status"] == "AWAITING_APPROVAL"


def test_audit_history_preserved_without_rewriting_details(client, operator_headers, admin_headers):
    inc = client.post(
        "/api/incidents",
        json={
            "title": "Temporary Test Incident",
            "description": "Verify audit preservation",
            "severity": "MEDIUM",
            "auto_analyze": False,
        },
        headers=operator_headers,
    ).json()["data"]
    inc_id = inc["id"]

    before_logs = client.get(f"/api/incidents/{inc_id}/audit-logs", headers=admin_headers).json()["data"]
    original_details = {l["action"]: l["details"] for l in before_logs}

    del_resp = client.delete(f"/api/incidents/{inc_id}", headers=admin_headers)
    assert del_resp.status_code == 200

    all_logs = client.get("/api/audit-logs", headers=admin_headers).json()["data"]
    preserved = [l for l in all_logs if l.get("original_incident_id") == inc_id]
    deleted_event = [l for l in preserved if l["action"] == "INCIDENT_DELETED"]
    assert len(preserved) >= 3  # INCIDENT_CREATED, AUTO_TICKET_CREATED, INCIDENT_DELETED
    assert len(deleted_event) == 1
    assert deleted_event[0]["actor"] == "admin"
    # Historical details and timestamps are preserved unmodified
    for action, details in original_details.items():
        matching = [l for l in preserved if l["action"] == action]
        assert matching and matching[0]["details"] == details
