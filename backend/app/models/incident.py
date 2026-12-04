"""Incident ORM model."""

from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Incident(Base):
    """Represents a detected IT infrastructure incident."""

    __tablename__ = "incidents"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    source = Column(String(100), nullable=False, default="manual")
    category = Column(String(100), nullable=True)
    severity = Column(String(20), nullable=False, default="MEDIUM", index=True)
    original_severity = Column(String(20), nullable=True)
    ai_severity = Column(String(20), nullable=True)
    effective_severity = Column(String(20), nullable=True)
    is_seeded = Column(Integer, nullable=False, default=0)
    status = Column(String(30), nullable=False, default="DETECTED", index=True)
    root_cause = Column(Text, nullable=True)
    recommended_action = Column(Text, nullable=True)
    fingerprint = Column(String(255), nullable=True, index=True)
    monitored_target = Column(String(150), nullable=True)
    occurrence_count = Column(Integer, nullable=False, default=1)
    first_seen_at = Column(DateTime(timezone=True), nullable=True, default=utcnow)
    last_seen_at = Column(DateTime(timezone=True), nullable=True, default=utcnow)
    evidence_json = Column(Text, nullable=True)
    analysis_status = Column(String(30), nullable=False, default="PENDING")
    analysis_confidence = Column(String(20), nullable=True)
    recommended_runbook_id = Column(String(50), nullable=True)
    recommended_runbook_version = Column(String(30), nullable=True)
    analysis_provider = Column(String(50), nullable=True)
    analysis_model = Column(String(100), nullable=True)
    analysis_fallback_used = Column(Integer, nullable=True)
    analysis_json = Column(Text, nullable=True)
    analyzed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
    resolved_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    tickets = relationship("Ticket", back_populates="incident", cascade="all, delete-orphan")
    executions = relationship("Execution", back_populates="incident", cascade="all, delete-orphan")
    approvals = relationship("Approval", back_populates="incident", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="incident", passive_deletes=True)
