# Autonomous IT Incident Triage & Runbook Execution Agent — Backend

FastAPI + SQLite + WebSocket backend for the **HealtrixOps** hackathon project.

## Quick Start

```bash
cd backend
cp .env.example .env
pip install -r requirements.txt
python seed.py          # Optional: seeds demo data (also auto-seeds on startup if empty)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- **Swagger UI:** `http://localhost:8000/docs`
- **Health Check:** `GET http://localhost:8000/api/health`
- **WebSocket:** `ws://localhost:8000/ws/incidents`

## Architecture

```text
backend/
├── app/
│   ├── main.py          # FastAPI app, CORS, exception handlers, /api/health, /ws/incidents
│   ├── config.py        # Environment configuration
│   ├── database.py      # SQLAlchemy engine & SQLite initialization
│   ├── models/          # Incident, Ticket, Execution, Approval, AuditLog
│   ├── schemas/         # Pydantic request/response validation schemas
│   ├── routes/          # REST API endpoints
│   ├── services/        # Business logic & Member 3 / Member 4 integration adapters
│   ├── websocket/       # Real-time ConnectionManager
│   └── utils/           # Structured JSON logger
├── data/                # SQLite database storage
├── tests/               # Pytest automated test suite
├── seed.py              # Demo data seeder
├── requirements.txt
├── .env.example
└── API_INTEGRATION.md   # Integration contract for Frontend, AI, and Monitoring teams
```

## Team Integration Points

- **Member 1 (Frontend):** See [API_INTEGRATION.md](./API_INTEGRATION.md) for all REST endpoints, standard response envelopes, and WebSocket events.
- **Member 3 (AI Engine):** Configure `AI_MODULE_URL` and set `USE_MOCK_AI=false` in `.env`.
- **Member 4 (Monitoring & Docker Execution):** Post alerts to `POST /api/monitoring/events`, update executions via `PATCH /api/executions/{id}`, or set `EXECUTION_MODULE_URL` and `USE_MOCK_EXECUTION=false` in `.env`.

## Security Controls

- All inputs validated via Pydantic schemas.
- Parameterized queries via SQLAlchemy ORM (SQL injection protection).
- Only predefined, registered runbook IDs (`SYS-001`, `CPU-001`, `DB-001`, `MEM-001`, `APP-001`) can be dispatched; arbitrary shell commands are rejected.
- High-risk / approval-required runbooks are blocked in `AWAITING_APPROVAL` until explicitly approved via `POST /api/approvals/{id}/approve`.
- Structured JSON logging and immutable `audit_logs` table.
- Configurable CORS via `CORS_ORIGINS`.

## Running Tests

```bash
cd backend
pytest -v
```
