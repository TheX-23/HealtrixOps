"""Incident, Monitoring Event, and AI Analysis Pydantic schemas."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator

SeverityType = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
IncidentStatusType = Literal[
    "DETECTED",
    "ANALYZING",
    "DIAGNOSED",
    "AWAITING_APPROVAL",
    "EXECUTING",
    "AWAITING_VERIFICATION",
    "RESOLVED",
    "FAILED",
]


class IncidentCreate(BaseModel):
    """Payload to create a new incident."""

    title: str = Field(..., min_length=3, max_length=255)
    description: str = Field(..., min_length=3, max_length=5000)
    source: str = Field(default="manual", min_length=1, max_length=100)
    monitored_target: Optional[str] = Field(default=None, max_length=150)
    category: Optional[str] = Field(default=None, max_length=100)
    severity: SeverityType = Field(default="MEDIUM")
    logs: Optional[str] = Field(default=None, max_length=10000)
    metrics: Optional[Dict[str, Any]] = Field(default=None)
    auto_analyze: bool = Field(
        default=True,
        description="Whether to automatically trigger AI analysis upon creation.",
    )


class IncidentUpdate(BaseModel):
    """Payload to update an existing incident."""

    title: Optional[str] = Field(default=None, min_length=3, max_length=255)
    description: Optional[str] = Field(default=None, min_length=3, max_length=5000)
    source: Optional[str] = Field(default=None, min_length=1, max_length=100)
    category: Optional[str] = Field(default=None, max_length=100)
    severity: Optional[SeverityType] = None
    status: Optional[IncidentStatusType] = None
    root_cause: Optional[str] = Field(default=None, max_length=5000)
    recommended_action: Optional[str] = Field(default=None, max_length=5000)


class IncidentResponse(BaseModel):
    """Serialized incident record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    source: str
    category: Optional[str] = None
    severity: str
    original_severity: Optional[str] = None
    ai_severity: Optional[str] = None
    effective_severity: Optional[str] = None
    is_seeded: int = 0
    status: str
    root_cause: Optional[str] = None
    recommended_action: Optional[str] = None
    fingerprint: Optional[str] = None
    monitored_target: Optional[str] = None
    occurrence_count: int = 1
    evidence_json: Optional[str] = None
    first_seen_at: Optional[datetime] = None
    last_seen_at: Optional[datetime] = None
    analysis_status: Optional[str] = None
    analysis_confidence: Optional[str] = None
    recommended_runbook_id: Optional[str] = None
    recommended_runbook_version: Optional[str] = None
    analysis_provider: Optional[str] = None
    analysis_model: Optional[str] = None
    analysis_fallback_used: Optional[bool] = None
    analyzed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    resolved_at: Optional[datetime] = None


class MonitoringEventCreate(BaseModel):
    """Incoming monitoring alert compatible with both backend and frontend payloads."""

    title: Optional[str] = Field(default=None, min_length=3, max_length=255)
    description: Optional[str] = Field(default=None, min_length=3, max_length=5000)
    event_type: Optional[str] = Field(default=None, max_length=100)
    message: Optional[str] = Field(default=None, max_length=5000)
    metric_name: Optional[str] = Field(default=None, max_length=100)
    observed_value: Optional[float] = None
    threshold: Optional[float] = None
    source: str = Field(default="monitoring_agent", max_length=100)
    monitored_target: Optional[str] = Field(default=None, max_length=150)
    severity: SeverityType = Field(default="HIGH")
    logs: Optional[str] = Field(default=None, max_length=10000)
    metrics: Optional[Dict[str, Any]] = Field(default=None)
    timestamp: Optional[datetime] = None

    @model_validator(mode="before")
    @classmethod
    def _normalize_payload(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        normalized = dict(data)
        if not normalized.get("title"):
            event_type = normalized.get("event_type") or normalized.get("metric_name") or "Monitoring Alert"
            normalized["title"] = str(event_type).replace("_", " ").strip().title()
        if not normalized.get("description"):
            if normalized.get("message"):
                normalized["description"] = str(normalized["message"]).strip()
            elif normalized.get("metric_name") is not None and normalized.get("observed_value") is not None:
                normalized["description"] = (
                    f"{normalized['metric_name']} observed at {normalized['observed_value']}"
                    + (f" (threshold {normalized['threshold']})" if normalized.get("threshold") is not None else "")
                )
        if not normalized.get("title") or len(str(normalized["title"]).strip()) < 3:
            raise ValueError("title or event_type (min 3 chars) is required")
        if not normalized.get("description") or len(str(normalized["description"]).strip()) < 3:
            raise ValueError("description or message (min 3 chars) is required")
        return normalized


class AIAnalysisRequest(BaseModel):
    """Contract sent to Member 3's AI incident analysis module."""

    incident_id: int
    title: str
    description: str
    logs: Optional[str] = ""
    metrics: Dict[str, Any] = Field(default_factory=dict)


class AIAnalysisResponse(BaseModel):
    """Expected contract returned from the AI incident analysis module."""

    category: str
    severity: SeverityType
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    summary: Optional[str] = None
    root_cause: str
    evidence: List[str] = Field(default_factory=list)
    alternative_causes: List[str] = Field(default_factory=list)
    recommended_action: str
    runbook_id: Optional[str] = None
    recommended_parameters: Dict[str, Any] = Field(default_factory=dict)
    risk_level: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "MEDIUM"
    requires_approval: bool = True
    explanation: Optional[str] = None
    provider: Optional[str] = None
    model_used: Optional[str] = None
    fallback_used: bool = False
    latency_ms: Optional[int] = None
    analyzed_at: Optional[str] = None
    is_mock: bool = False
