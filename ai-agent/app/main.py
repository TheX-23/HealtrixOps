"""FastAPI entrypoint for the HealtrixOps AI Agent microservice."""

import asyncio
from contextlib import asynccontextmanager
import os
from fastapi import FastAPI
from app.config import settings
from app.routes.ai import router as ai_router
from app.services.diagnostics_service import diagnostics_service


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Verify configured AI providers on startup so /api/ai/status reports live state."""
    if settings.APP_ENV != "test" and "PYTEST_CURRENT_TEST" not in os.environ:
        await asyncio.to_thread(diagnostics_service.verify_configured_providers)
    yield


app = FastAPI(
    title="HealtrixOps AI Agent",
    description="Dual-provider (Groq -> Gemini -> Rule-based) incident triage & runbook intelligence.",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(ai_router, prefix="/api/ai", tags=["AI Diagnostics"])


@app.get("/api/health", tags=["Health"])
def health():
    return {"status": "healthy", "service": "ai-agent"}
