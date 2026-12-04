# API Integration Guide (Frontend, AI & Monitoring)

**Base URL:** `http://localhost:8000`  
**Swagger Docs:** `http://localhost:8000/docs`  
**WebSocket URL:** `ws://localhost:8000/ws/incidents`

## 1. Standard Response Envelope (Member 1 – React Frontend)

All REST endpoints return a consistent JSON structure:

```json
{
  "success": true,
  "message": "Incident created successfully",
  "data": {}
}
```

Errors return:
```json
{
  "success": false,
  "message": "Invalid request payload",
  "data": { "errors": [...] }
}
```

## 2. REST Endpoints Reference

### Health
- `GET /api/health` — Returns backend status, SQLite status, and active AI/execution mode (`mock` or `external`).

### Incidents
- `GET /api/incidents?severity=CRITICAL&status=AWAITING_APPROVAL&category=DATABASE`
- `GET /api/incidents/{id}`
- `POST /api/incidents`
  ```json
  {
    "title": "Database Connection Failure",
    "description": "Application cannot connect to database",
    "source": "app_health_probe",
    "severity": "HIGH",
    "logs": "Connection refused",
    "metrics": { "cpu": 45, "memory": 70 },
    "auto_analyze": true
  }
  ```
  *Automatically creates an associated ticket and runs AI triage when `auto_analyze` is `true`.*
- `PATCH /api/incidents/{id}` — Update status, severity, root_cause, etc.
- `DELETE /api/incidents/{id}` — Deletes an incident (blocked with `409 Conflict` if an execution is `RUNNING`).
- `GET /api/incidents/{id}/audit-logs` — Returns audit trail for the incident.

### Tickets
- `GET /api/tickets?status=OPEN&incident_id=1`
- `GET /api/tickets/{id}`
- `POST /api/tickets`
- `PATCH /api/tickets/{id}`

### Monitoring (Member 4)
- `GET /api/monitoring/metrics` — Live CPU, memory, disk usage, and uptime.
- `POST /api/monitoring/events` — Ingests monitoring alerts and creates + triages an incident.

### Runbooks & Executions (Member 4)
- `GET /api/runbooks` — Lists registered predefined runbooks (`SYS-001`, `CPU-001`, `DB-001`, `MEM-001`, `APP-001`).
- `GET /api/runbooks/{id}`
- `POST /api/runbooks/execute`
  ```json
  {
    "incident_id": 1,
    "runbook_id": "DB-001",
    "requested_by": "sre_operator"
  }
  ```
  *High-risk or approval-required runbooks are held in `AWAITING_APPROVAL` and create an approval request.*
- `GET /api/executions?incident_id=1&status=SUCCESS`
- `GET /api/executions/{id}`
- `POST /api/executions`
- `PATCH /api/executions/{id}` — Update status (`RUNNING`, `SUCCESS`, `FAILED`) and `output`.

### Approvals (Member 1)
- `GET /api/approvals?status=PENDING`
- `POST /api/approvals/{id}/approve` — Body: `{ "actor": "admin", "comment": "Approved" }`
- `POST /api/approvals/{id}/reject` — Body: `{ "actor": "admin", "comment": "Not safe" }`

### Analytics (Member 1 – Recharts)
- `GET /api/analytics/overview`
- `GET /api/analytics/trends` — Daily incident counts grouped by severity (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`, `total`).

## 3. WebSocket Events (`ws://localhost:8000/ws/incidents`)

Every event has the shape:
```json
{
  "event": "incident_created",
  "data": {
    "incident_id": 1,
    "severity": "CRITICAL",
    "status": "DETECTED"
  }
}
```

Supported events:
- `incident_created`
- `incident_severity_changed`
- `ai_analysis_completed`
- `approval_requested`
- `approval_granted`
- `approval_rejected`
- `execution_started`
- `execution_completed`
- `execution_failed`
- `incident_resolved`

## 4. AI Module Contract (Member 3)

When `USE_MOCK_AI=false` and `AI_MODULE_URL` is set, the backend `POST`s:
```json
{
  "incident_id": 1,
  "title": "Database Connection Failure",
  "description": "Application cannot connect to database",
  "logs": "Connection refused",
  "metrics": { "cpu": 45, "memory": 70 }
}
```
And expects:
```json
{
  "category": "DATABASE",
  "severity": "HIGH",
  "root_cause": "Database service unavailable",
  "recommended_action": "Restart database service",
  "runbook_id": "DB-001",
  "risk_level": "MEDIUM",
  "requires_approval": true
}
```
