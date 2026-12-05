# HEALTRIX AI — Project Context

## Architecture
- **Frontend (`frontend/`)**: React + TypeScript + Vite + Tailwind CSS v4 + TanStack Query + Zustand + Recharts + Framer Motion + Sonner. Runs on `http://localhost:5173`.
- **Backend (`backend/`)**: FastAPI + SQLite (`data/healtrixops.db`) + `psutil` + WebSocket (`/ws/incidents`). Runs on `http://localhost:8000`.
- **AI Agent (`ai-agent/`)**: Groq primary (`llama-3.3-70b-versatile`) + Gemini fallback (`gemini-3.5-flash-lite`) + rule-based fallback. Runs on `http://localhost:8001`.
- **Docker (`docker/docker-compose.yml`)**: Controlled demo targets (`demo-server` nginx:alpine, `demo-db` postgres:16-alpine).

## API Contracts (Port 8000)
- `GET /api/health` — Backend, DB, AI/execution mode
- `GET /api/monitoring/metrics`, `POST /api/monitoring/events` — Host telemetry & event triggers
- `GET/POST /api/incidents`, `GET/PATCH/DELETE /api/incidents/{id}`, `GET /api/incidents/{id}/audit-logs`
- `GET /api/runbooks`, `POST /api/runbooks/execute`
- `GET /api/executions`, `GET /api/approvals`, `POST /api/approvals/{id}/approve|reject`
- `GET/POST/PATCH /api/tickets`, `GET /api/analytics/overview|trends`
- `POST /api/chat/stream|message`, `GET/POST/DELETE /api/chat/conversations` (uses `X-Session-ID` + read-only infra tools)
- `WS /ws/incidents` — Real-time event stream

## Completed
- Full React/TS frontend with Obsidian-Amber-Cyan theme, fixed 56px navbar, `h-[100dvh]` shell
- 3D Canvas `NeuralSphere`, `SpeedometerGauge` cluster, `UptimeInstrument`, `TopologyMap`, `IncidentSimulator`
- Healtrix AI Copilot (Groq/Gemini streaming + tool-calling + session isolation)
- 8-stage AI Investigation lifecycle on `AIDiagnosis.tsx`

## Pending
- End-to-end live browser QA pass when needed
