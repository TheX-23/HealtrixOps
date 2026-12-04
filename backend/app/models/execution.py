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
    runbook_name = Column(String(150), nullable=False)
    command = Column(String(255), nullable=False)
    execution_status = Column(String(30), nullable=False, default="PENDING", index=True)
    output = Column(Text, nullable=True)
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
    risk_level = Column(String(20), nullable=False, default="HIGH")
    approval_status = Column(String(20), nullable=False, default="PENDING", index=True)
    approved_by = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    approved_at = Column(DateTime(timezone=True), nullable=True)

    incident = relationship("Incident", back_populates="approvals")
    execution = relationship("Execution", back_populates="approvals")
