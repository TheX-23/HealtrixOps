# HealtrixOps – Autonomous IT Incident Triage & Runbook Execution Agent

**Event:** HYPERION 2026

> **Scope Note:** Docker deployment (Phase 11) has been intentionally removed from the current MVP scope. HealtrixOps runs natively on local Windows/Python/Node.js with isolated in-process demo fixtures.

## Architecture

```text
psutil + Service Probes -> MonitoringService -> Deduplication (fingerprint)
-> Incident + Auto-Ticket (SQLite) -> AI Orchestrator (Groq -> Gemini -> Rule-Based)
-> Authoritative Runbook Registry (shared/runbooks.json) -> Target & Parameter Validation
-> Risk Policy -> Human Approval (Admin RBAC + Snapshot Hash)
-> Controlled RecoveryExecutor -> Independent VerificationService
-> Incident Resolution + Ticket Sync -> Authenticated WebSocket & React Dashboard
```

## Quick Start (Local Windows)

1. **AI Agent (Port 8001)**
   ```powershell
   Set-Location d:\Programs\HealtrixOps\ai-agent
   python -m uvicorn app.main:app --host 0.0.0.0 --port 8001
   ```
2. **Backend (Port 8000)**
   ```powershell
   Set-Location d:\Programs\HealtrixOps\backend
   alembic upgrade head
   python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```
3. **Frontend (Port 5173)**
   ```powershell
   Set-Location d:\Programs\HealtrixOps\frontend
   npm run dev
   ```

## Security & Safety Model

- `AUTH_ENABLED=true` by default; role-based tokens (`ADMIN_API_TOKEN`, `OPERATOR_API_TOKEN`, `MONITORING_API_TOKEN`, `EXECUTOR_API_TOKEN`) configured via `backend/.env`.
- WebSocket `/ws/incidents` authenticates via headers or first-message `{"type":"auth","token":"..."}` handshake; query-string tokens are rejected.
- `RECOVERY_MODE=disabled` by default; `RECOVERY_KILL_SWITCH=true` halts all execution.
- Host-level recovery is prohibited; only explicitly registered isolated demo targets (`demo-web`, `demo-api`, `demo-cache`, `demo-storage`) are eligible, using isolated in-process/temp-directory fixtures (not host or container restarts). Unsupported handlers (`CPU-001`, `DB-001`) remain disabled.
- Execution `SUCCESS` transitions incidents to `AWAITING_VERIFICATION`; only independent `VerificationService` (`VERIFIED_RECOVERY`) resolves incidents.

## Manual Verification & Tests

1. Open `http://localhost:5173` and sign in with `OPERATOR_API_TOKEN` or `ADMIN_API_TOKEN` from `backend/.env`.
2. Verify Dashboard, Monitoring, and WebSocket (`Connected`) load without `401` errors.
3. Confirm operator role cannot approve high-risk actions, while admin role can.
4. Run automated verification suites:
   ```powershell
   Set-Location d:\Programs\HealtrixOps\backend; python -m pytest -q
   Set-Location d:\Programs\HealtrixOps\ai-agent; python -m pytest -q
   Set-Location d:\Programs\HealtrixOps\frontend; npm run build
   ```
