"""FastAPI entrypoint for the HealtrixOps AI Agent microservice."""

from fastapi import FastAPI
from app.routes.ai import router as ai_router

app = FastAPI(
    title="HealtrixOps AI Agent (Member 3)",
    description="Dual-provider (Groq -> Gemini -> Rule-based) incident triage & runbook intelligence.",
    version="1.0.0",
)

app.include_router(ai_router, prefix="/api/ai", tags=["AI Diagnostics"])


@app.get("/api/health", tags=["Health"])
def health():
    return {"status": "healthy", "service": "ai-agent"}
