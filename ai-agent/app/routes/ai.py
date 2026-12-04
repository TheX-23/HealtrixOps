"""AI triage and provider diagnostics router."""

import hmac
from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException, status

from app.config import settings
from app.schemas import (
    DiagnosticResponse,
    IncidentAnalysisRequest,
    IncidentAnalysisResponse,
    ProviderTestResult,
)
from app.services.ai_orchestrator import ai_orchestrator
from app.services.diagnostics_service import diagnostics_service
from app.services.incident_analyzer import analyze_incident

router = APIRouter()


def require_diagnostics_access(
    x_admin_token: Optional[str] = Header(default=None, alias="X-Admin-Token")
) -> None:
    """Restrict diagnostic endpoints to development mode or valid admin token."""
    if settings.ADMIN_DIAGNOSTICS_TOKEN:
        if not x_admin_token or not hmac.compare_digest(
            x_admin_token, settings.ADMIN_DIAGNOSTICS_TOKEN
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admin diagnostics token required.",
            )
    elif settings.APP_ENV not in ("development", "dev", "local", "test"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Diagnostic endpoints are disabled outside development without an admin token.",
        )


@router.post("/analyze", response_model=IncidentAnalysisResponse)
def analyze_endpoint(payload: IncidentAnalysisRequest):
    return analyze_incident(payload)


@router.get("/status")
def ai_status():
    return ai_orchestrator.get_status()


@router.post(
    "/test/groq",
    response_model=ProviderTestResult,
    dependencies=[Depends(require_diagnostics_access)],
)
def test_groq_provider():
    return diagnostics_service.test_provider("groq")


@router.post(
    "/test/gemini",
    response_model=ProviderTestResult,
    dependencies=[Depends(require_diagnostics_access)],
)
def test_gemini_provider():
    return diagnostics_service.test_provider("gemini")


@router.post(
    "/test/failover",
    response_model=DiagnosticResponse,
    dependencies=[Depends(require_diagnostics_access)],
)
def test_ai_failover():
    return diagnostics_service.test_failover()


@router.post(
    "/test/incident",
    response_model=DiagnosticResponse,
    dependencies=[Depends(require_diagnostics_access)],
)
def test_synthetic_incident():
    return diagnostics_service.test_synthetic_incident()
