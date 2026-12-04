"""Incident, Monitoring Event, and AI Analysis Pydantic schemas."""

from datetime import datetime
from typing import Any, Dict, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field

SeverityType = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
IncidentStatusType = Literal[
    "DETECTED",
    "ANALYZING",
    "DIAGNOSED",
    "AWAITING_APPROVAL",
    "EXECUTING",
    "RESOLVED",
    "FAILED",
]


class IncidentCreate(BaseModel):
    """Payload to create a new incident."""

    title: str = Field(..., min_length=3, max_length=255)
    description: str = Field(..., min_length=3, max_length=5000)
    source: str = Field(default="manual", min_length=1, max_length=100)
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
    status: str
    root_cause: Optional[str] = None
    recommended_action: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    resolved_at: Optional[datetime] = None


class MonitoringEventCreate(BaseModel):
    """Incoming monitoring alert from Member 4's monitoring module."""

    title: str = Field(..., min_length=3, max_length=255)
    description: str = Field(..., min_length=3, max_length=5000)
    source: str = Field(default="monitoring_agent", max_length=100)
    severity: SeverityType = Field(default="HIGH")
    logs: Optional[str] = Field(default=None, max_length=10000)
    metrics: Optional[Dict[str, Any]] = Field(default=None)


class AIAnalysisRequest(BaseModel):
    """Contract sent to Member 3's AI incident analysis module."""

    incident_id: int
    title: str
    description: str
    logs: Optional[str] = ""
    metrics: Dict[str, Any] = Field(default_factory=dict)


class AIAnalysisResponse(BaseModel):
    """Expected contract returned from Member 3's AI incident analysis module."""

    category: str
    severity: SeverityType
    root_cause: str
    recommended_action: str
    runbook_id: Optional[str] = None
    risk_level: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "MEDIUM"
    requires_approval: bool = True
    is_mock: bool = False
