"""Comprehensive API and workflow tests for HealtrixOps backend."""

from seed import seed_demo_data


def test_health_check(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["status"] == "healthy"
    assert body["data"]["database"] == "connected"


def test_database_seed_and_retrieval(client, test_db, operator_headers):
    db = test_db()
    try:
        assert seed_demo_data(db) is True
        assert seed_demo_data(db) is False  # Idempotent
    finally:
        db.close()

    resp = client.get("/api/incidents", headers=operator_headers)
    assert resp.status_code == 200
    incidents = resp.json()["data"]
    assert len(incidents) == 5

    overview = client.get("/api/analytics/overview", headers=operator_headers).json()["data"]
    assert overview["total_incidents"] == 5
    assert overview["resolved_incidents"] == 2
    assert overview["critical_incidents"] == 2
    assert overview["pending_approvals"] == 2


def test_incident_creation_and_automatic_ticket(client, operator_headers):
    payload = {
        "title": "Database Connection Failure",
        "description": "Application cannot connect to primary database",
        "source": "app_probe",
        "severity": "HIGH",
        "logs": "Connection refused on port 5432",
        "metrics": {"cpu": 45, "memory": 70},
        "auto_analyze": True,
    }
    resp = client.post("/api/incidents", json=payload, headers=operator_headers)
    assert resp.status_code == 201
    data = resp.json()["data"]
    incident_id = data["id"]
    assert data["category"] == "DATABASE"
    assert data["status"] == "AWAITING_APPROVAL"

    # Verify automatic ticket creation
    tickets_resp = client.get(f"/api/tickets?incident_id={incident_id}", headers=operator_headers)
    assert tickets_resp.status_code == 200
    tickets = tickets_resp.json()["data"]
    assert len(tickets) == 1
    assert tickets[0]["incident_id"] == incident_id

    # Verify incident retrieval
    get_resp = client.get(f"/api/incidents/{incident_id}", headers=operator_headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["data"]["title"] == "Database Connection Failure"


def test_approval_workflow_and_execution_guardrails(
    client, operator_headers, admin_headers, executor_headers
):
    # Create incident that triggers AI analysis + approval request (DB-001)
    create_resp = client.post(
        "/api/incidents",
        json={
            "title": "Server Down",
            "description": "Web node unreachable",
            "monitored_target": "demo-web",
            "severity": "HIGH",
            "auto_analyze": True,
        },
        headers=operator_headers,
    )
    incident_id = create_resp.json()["data"]["id"]

    # Check pending approval was created
    approvals = client.get("/api/approvals?status=PENDING", headers=operator_headers).json()["data"]
    assert len(approvals) == 1
    approval_id = approvals[0]["id"]
    execution_id = approvals[0]["execution_id"]

    # Attempting to bypass approval via PATCH /api/executions/{id} must fail with 403
    bypass_resp = client.patch(
        f"/api/executions/{execution_id}",
        json={"execution_status": "SUCCESS", "output": "unauthorized bypass"},
        headers=executor_headers,
    )
    assert bypass_resp.status_code == 403

    # Approve the action (actor identity is derived from admin token, ignoring payload.actor)
    approve_resp = client.post(
        f"/api/approvals/{approval_id}/approve",
        json={"actor": "admin_sre", "comment": "Approved for recovery"},
        headers=admin_headers,
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["data"]["approval_status"] == "APPROVED"
    assert approve_resp.json()["data"]["approved_by"] == "admin"
    history = client.get("/api/approvals", headers=operator_headers).json()["data"]
    row = next(item for item in history if item["id"] == approval_id)
    assert row["incident_id"] == incident_id
    assert row["incident_title"] and row["runbook_name"]
    assert row["decision_comment"] == "Approved for recovery"
    assert row["created_at"] and row["approved_at"]
    for action in ("approve", "reject"):
        replay = client.post(
            f"/api/approvals/{approval_id}/{action}",
            json={"comment": "Replayed review"}, headers=admin_headers,
        )
        assert replay.status_code == 409

    # Execution should now have run (mock) and moved incident to AWAITING_VERIFICATION (not RESOLVED)
    exec_resp = client.get(f"/api/executions/{execution_id}", headers=operator_headers)
    assert exec_resp.status_code == 200
    assert exec_resp.json()["data"]["execution_status"] == "SUCCESS"

    inc_resp = client.get(f"/api/incidents/{incident_id}", headers=operator_headers)
    assert inc_resp.json()["data"]["status"] == "AWAITING_VERIFICATION"
    assert inc_resp.json()["data"]["resolved_at"] is None


def test_approval_rejection(client, operator_headers, admin_headers):
    create_resp = client.post(
        "/api/incidents",
        json={
            "title": "Server Down",
            "description": "Host unreachable",
            "severity": "CRITICAL",
            "auto_analyze": True,
        },
        headers=operator_headers,
    )
    incident_id = create_resp.json()["data"]["id"]
    approvals = client.get("/api/approvals?status=PENDING", headers=operator_headers).json()["data"]
    approval_id = approvals[0]["id"]
    execution_id = approvals[0]["execution_id"]

    missing_reason = client.post(
        f"/api/approvals/{approval_id}/reject", json={"comment": " "}, headers=admin_headers,
    )
    assert missing_reason.status_code == 422
    reject_resp = client.post(
        f"/api/approvals/{approval_id}/reject",
        json={"actor": "sec_lead", "comment": "Maintenance window active"},
        headers=admin_headers,
    )
    assert reject_resp.status_code == 200
    assert reject_resp.json()["data"]["approval_status"] == "REJECTED"
    assert reject_resp.json()["data"]["approved_by"] == "admin"

    exec_resp = client.get(f"/api/executions/{execution_id}", headers=operator_headers)
    assert exec_resp.json()["data"]["execution_status"] == "REJECTED"

    inc_resp = client.get(f"/api/incidents/{incident_id}", headers=operator_headers)
    assert inc_resp.json()["data"]["status"] == "DIAGNOSED"


def test_execution_status_updates_and_runbook_validation(
    client, operator_headers, executor_headers
):
    inc = client.post(
        "/api/incidents",
        json={
            "title": "Memory Usage Warning",
            "description": "High cache usage",
            "severity": "MEDIUM",
            "auto_analyze": False,
        },
        headers=operator_headers,
    ).json()["data"]

    # Reject unknown/arbitrary runbook command
    bad_rb = client.post(
        "/api/runbooks/execute",
        json={"incident_id": inc["id"], "runbook_id": "rm -rf /"},
        headers=operator_headers,
    )
    assert bad_rb.status_code == 400

    # Register low-risk execution via /api/executions and transition PENDING -> RUNNING -> SUCCESS
    reg_resp = client.post(
        "/api/executions",
        json={
            "incident_id": inc["id"],
            "runbook_id": "MEM-001",
            "parameters": {"target_service": "demo-cache"},
            "requested_by": "member4",
        },
        headers=operator_headers,
    )
    assert reg_resp.status_code == 201
    exec_id = reg_resp.json()["data"]["id"]

    run_resp = client.patch(
        f"/api/executions/{exec_id}",
        json={"execution_status": "RUNNING"},
        headers=executor_headers,
    )
    assert run_resp.status_code == 200

    patch_resp = client.patch(
        f"/api/executions/{exec_id}",
        json={"execution_status": "SUCCESS", "output": "Cache flushed cleanly."},
        headers=executor_headers,
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["data"]["execution_status"] == "SUCCESS"


def test_analytics_calculations(client, operator_headers):
    client.post(
        "/api/incidents",
        json={
            "title": "Memory Usage Warning",
            "description": "High RAM",
            "severity": "MEDIUM",
            "auto_analyze": False,
        },
        headers=operator_headers,
    )
    inc2 = client.post(
        "/api/incidents",
        json={
            "title": "Server Down",
            "description": "Node offline",
            "severity": "CRITICAL",
            "auto_analyze": False,
        },
        headers=operator_headers,
    ).json()["data"]

    # Mock execution moves inc2 to AWAITING_VERIFICATION (never RESOLVED without verification)
    exec_resp = client.post(
        "/api/runbooks/execute",
        json={
            "incident_id": inc2["id"],
            "runbook_id": "MEM-001",
            "parameters": {"target_service": "demo-cache"},
        },
        headers=operator_headers,
    )
    assert exec_resp.status_code == 202
    assert exec_resp.json()["data"]["execution_status"] == "SUCCESS"

    overview = client.get("/api/analytics/overview", headers=operator_headers).json()["data"]
    assert overview["total_incidents"] == 2
    assert overview["resolved_incidents"] == 0
    assert overview["active_incidents"] == 2
    assert overview["critical_incidents"] == 1

    trends = client.get("/api/analytics/trends", headers=operator_headers).json()["data"]
    assert len(trends) == 1
    assert trends[0]["total"] == 2
    assert trends[0]["CRITICAL"] == 1
    assert trends[0]["MEDIUM"] == 1


def test_monitoring_and_invalid_requests(client, operator_headers):
    metrics_resp = client.get("/api/monitoring/metrics", headers=operator_headers)
    assert metrics_resp.status_code == 200
    metrics = metrics_resp.json()["data"]
    assert "cpu_usage_percent" in metrics
    assert "memory_usage_percent" in metrics
    assert "disk_usage_percent" in metrics
    assert "system_uptime_seconds" in metrics

    # Invalid severity -> 422
    invalid_resp = client.post(
        "/api/incidents",
        json={"title": "Bad", "description": "Invalid severity", "severity": "EXTREME"},
        headers=operator_headers,
    )
    assert invalid_resp.status_code == 422

    # Non-existent incident -> 404
    not_found = client.get("/api/incidents/99999", headers=operator_headers)
    assert not_found.status_code == 404


def test_websocket_connection(client, operator_headers):
    with client.websocket_connect("/ws/incidents", headers=operator_headers) as websocket:
        websocket.send_text("ping")


def test_ai_diagnostics_routes_registered_in_openapi(client):
    openapi = client.get("/openapi.json").json()
    paths = set(openapi.get("paths", {}).keys())
    expected = {
        "/api/ai/status",
        "/api/ai/test/groq",
        "/api/ai/test/gemini",
        "/api/ai/test/failover",
        "/api/ai/test/incident",
    }
    assert expected.issubset(paths)
