

Dual-provider AI incident triage & runbook intelligence service using **Groq** (primary), **Google Gemini** (fallback), and a deterministic **rule-based fallback engine**.

## Setup & Run

```bash
cd ai-agent
cp .env.example .env
# Add GROQ_API_KEY and/or GEMINI_API_KEY in .env
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8001
```

## Backend Integration (Member 2)

In `backend/.env`:
```env
AI_MODULE_URL=http://localhost:8001/api/ai/analyze
USE_MOCK_AI=false
```

## Endpoints

- `POST /api/ai/analyze` — Analyze incident data and return validated triage JSON.
- `GET /api/ai/status` — Provider availability and last successful provider (no secrets exposed).
- `GET /api/health` — Service health check.

## Running Tests

```bash
cd ai-agent
python -m pytest -v
```
