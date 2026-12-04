"""Execution and Approval ORM models."""

from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Execution(Base):
    """Represents a runbook execution attempt for an incident."""

    __tablename__ = "executions"

    id = Column(Integer, primary_key=True, index=True)
    incident_id = Column(
        Integer, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    runbook_id = Column(String(50), nullable=True, index=True)
    runbook_version = Column(String(30), nullable=True)
    runbook_name = Column(String(150), nullable=False)
    command = Column(String(255), nullable=False)
    target_id = Column(String(150), nullable=True)
    parameters_json = Column(Text, nullable=True)
    requested_by = Column(String(100), nullable=True)
    approved_by = Column(String(100), nullable=True)
    execution_mode = Column(String(30), nullable=False, default="mock")
    execution_status = Column(String(30), nullable=False, default="PENDING", index=True)
    verification_status = Column(String(30), nullable=False, default="PENDING")
    output = Column(Text, nullable=True)
    error_reason = Column(Text, nullable=True)
    duration_ms = Column(Integer, nullable=True)
    is_seeded = Column(Integer, nullable=False, default=0)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    incident = relationship("Incident", back_populates="executions")
    approvals = relationship("Approval", back_populates="execution", cascade="all, delete-orphan")


class Approval(Base):
    """Represents a human-in-the-loop approval request for risky runbook actions."""

    __tablename__ = "approvals"

    id = Column(Integer, primary_key=True, index=True)
    incident_id = Column(
        Integer, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    execution_id = Column(
        Integer, ForeignKey("executions.id", ondelete="CASCADE"), nullable=True, index=True
    )
    requested_action = Column(String(255), nullable=False)
    runbook_id = Column(String(50), nullable=True)
    runbook_version = Column(String(30), nullable=True)
    target_id = Column(String(150), nullable=True)
    parameters_json = Column(Text, nullable=True)
    requested_by = Column(String(100), nullable=True)
    approval_snapshot_hash = Column(String(128), nullable=True)
    risk_level = Column(String(20), nullable=False, default="HIGH")
    approval_status = Column(String(20), nullable=False, default="PENDING", index=True)
    approved_by = Column(String(100), nullable=True)
    decision_comment = Column(Text, nullable=True)
    is_seeded = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)

    incident = relationship("Incident", back_populates="approvals")
    execution = relationship("Execution", back_populates="approvals")
