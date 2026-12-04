"""Pydantic schemas for AI incident analysis."""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

SeverityEnum = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
RiskEnum = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
CategoryEnum = Literal[
    "SERVER",
    "DATABASE",
    "PERFORMANCE",
    "NETWORK",
    "APPLICATION",
    "STORAGE",
    "UNKNOWN",
]
ProviderEnum = Literal["groq", "gemini", "rule_based"]


class IncidentAnalysisRequest(BaseModel):
    """Input contract received from Member 2's FastAPI backend."""

    incident_id: int
    title: str = Field(..., min_length=1, max_length=255)
    description: str = Field(..., min_length=1, max_length=5000)
    logs: Optional[str] = Field(default="", max_length=15000)
    metrics: Dict[str, Any] = Field(default_factory=dict)


class IncidentAnalysisResponse(BaseModel):
    """Validated structured AI analysis returned to the backend."""

    category: CategoryEnum
    severity: SeverityEnum
    confidence: float = Field(..., ge=0.0, le=1.0)
    summary: Optional[str] = None
    root_cause: str = Field(..., min_length=3)
    evidence: List[str] = Field(default_factory=list)
    alternative_causes: List[str] = Field(default_factory=list)
    recommended_action: str = Field(..., min_length=3)
    runbook_id: Optional[str] = None
    recommended_parameters: Dict[str, Any] = Field(default_factory=dict)
    risk_level: RiskEnum = "MEDIUM"
    requires_approval: bool = True
    explanation: str = Field(..., min_length=3)
    provider: ProviderEnum
    model_used: Optional[str] = None
    fallback_used: bool = False
    latency_ms: Optional[int] = None
    analyzed_at: Optional[str] = None


class ProviderTestResult(BaseModel):
    """Result of an individual AI provider health test."""

    provider: str
    success: bool
    model: str
    latency_ms: int
    message: str
    tested_at: str


class DiagnosticResponse(BaseModel):
    """Frontend-friendly diagnostic endpoint response."""

    success: bool
    results: Dict[str, Any]
