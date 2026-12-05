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
    target_id: Optional[str] = Field(default=None, max_length=150)
    requested_by: str = Field(default="system", max_length=100)
    parameters: Optional[Dict[str, Any]] = Field(default=None)


class ExecutionUpdate(BaseModel):
    """Payload to update execution status and output (e.g. from Member 4)."""

    execution_status: ExecutionStatusType
    output: Optional[str] = Field(default=None, max_length=20000)


class ExecutionResponse(BaseModel):
    """Serialized execution record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    incident_id: int
    runbook_id: Optional[str] = None
    runbook_version: Optional[str] = None
    runbook_name: str
    command: str
    target_id: Optional[str] = None
    execution_mode: str = "mock"
    execution_status: str
    verification_status: str = "PENDING"
    requested_by: Optional[str] = None
    output: Optional[str] = None
    error_reason: Optional[str] = None
    duration_ms: Optional[int] = None
    is_seeded: int = 0
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class RunbookParameterSpec(BaseModel):
    """Validation specification for an allowed runbook parameter."""

    type: Literal["string", "integer", "number", "boolean"]
    required: bool = False
    default: Optional[Any] = None
    description: str = ""
    allowed_values: Optional[List[Any]] = None
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    max_length: Optional[int] = None
    pattern: Optional[str] = None


class RunbookVerificationSpec(BaseModel):
    """Verification procedure metadata executed after runbook recovery."""

    procedure: str
    target_metric: Optional[str] = None
    operator: Optional[str] = None
    expected_value: Optional[Any] = None
    expected_condition: str
    required_samples: int = 2
    sampling_interval_seconds: float = 0.2
    observation_duration_seconds: int = 1
    timeout_seconds: int = 15
    failure_condition: Optional[str] = None


class RunbookInfo(BaseModel):
    """Predefined, validated runbook definition."""

    id: str
    version: str = "1.1.0"
    name: str
    category: str
    supported_categories: List[str] = Field(default_factory=list)
    action_kind: Literal["remediation", "diagnostic", "unsupported"] = "remediation"
    real_execution_supported: bool = False
    description: str
    preconditions: List[str] = Field(default_factory=list)
    applicable_targets: List[str] = Field(default_factory=list)
    risk_level: RiskLevelType
    requires_approval: bool
    action_identifier: str
    timeout_seconds: int = 60
    cooldown_seconds: int = 120
    max_attempts: int = 2
    enabled: bool = True
    steps: List[str]
    allowed_parameters: Dict[str, RunbookParameterSpec] = Field(default_factory=dict)
    verification: RunbookVerificationSpec
    failure_handling: Optional[str] = None
    rollback_metadata: Optional[Dict[str, Any]] = None


class RunbookExecuteRequest(BaseModel):
    """Request to execute a predefined runbook by ID."""

    incident_id: int = Field(..., gt=0)
    runbook_id: str = Field(..., min_length=2, max_length=50)
    target_id: Optional[str] = Field(default=None, max_length=150)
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
    runbook_id: Optional[str] = None
    runbook_version: Optional[str] = None
    target_id: Optional[str] = None
    risk_level: str
    approval_status: str
    approved_by: Optional[str] = None
    decision_comment: Optional[str] = None
    is_seeded: int = 0
    created_at: datetime
    approved_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    runbook_name: Optional[str] = None
    incident_title: Optional[str] = None
    affected_infrastructure: Optional[str] = None
    diagnosis: Optional[str] = None
    evidence: Optional[str] = None
    operational_impact: Optional[str] = None
    snapshot_recorded: bool = False
    execution_status: Optional[str] = None
    verification_status: Optional[str] = None


class AuditLogResponse(BaseModel):
    """Serialized audit log record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    incident_id: Optional[int] = None
    original_incident_id: Optional[int] = None
    action: str
    actor: str
    details: Optional[str] = None
    timestamp: datetime
