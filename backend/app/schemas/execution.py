"""Execution, Runbook, Approval, and AuditLog Pydantic schemas."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field

ExecutionStatusType = Literal[
    "PENDING", "AWAITING_APPROVAL", "RUNNING", "SUCCESS", "FAILED", "REJECTED"
]
RiskLevelType = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]


class ExecutionCreate(BaseModel):
    """Payload to register a runbook execution request."""

    incident_id: int = Field(..., gt=0)
    runbook_id: Optional[str] = Field(default=None, max_length=50)
    runbook_name: Optional[str] = Field(default=None, max_length=150)
    requested_by: str = Field(default="system", max_length=100)


class ExecutionUpdate(BaseModel):
    """Payload to update execution status and output (e.g. from Member 4)."""

    execution_status: ExecutionStatusType
    output: Optional[str] = Field(default=None, max_length=20000)


class ExecutionResponse(BaseModel):
    """Serialized execution record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    incident_id: int
    runbook_name: str
    command: str
    execution_status: str
    output: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class RunbookInfo(BaseModel):
    """Predefined, validated runbook definition."""

    id: str
    name: str
    category: str
    description: str
    risk_level: RiskLevelType
    requires_approval: bool
    action_identifier: str
    steps: List[str]


class RunbookExecuteRequest(BaseModel):
    """Request to execute a predefined runbook by ID."""

    incident_id: int = Field(..., gt=0)
    runbook_id: str = Field(..., min_length=2, max_length=50)
    requested_by: str = Field(default="operator", max_length=100)
    parameters: Optional[Dict[str, Any]] = Field(default=None)


class ApprovalActionRequest(BaseModel):
    """Payload for approving or rejecting a pending approval."""

    actor: str = Field(default="admin", min_length=2, max_length=100)
    comment: Optional[str] = Field(default=None, max_length=1000)


class ApprovalResponse(BaseModel):
    """Serialized approval record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    incident_id: int
    execution_id: Optional[int] = None
    requested_action: str
    risk_level: str
    approval_status: str
    approved_by: Optional[str] = None
    created_at: datetime
    approved_at: Optional[datetime] = None


class AuditLogResponse(BaseModel):
    """Serialized audit log record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    incident_id: Optional[int] = None
    action: str
    actor: str
    details: Optional[str] = None
    timestamp: datetime
