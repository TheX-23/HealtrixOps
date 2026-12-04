"""VerificationRecord ORM model for independent post-recovery verification."""

from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class VerificationRecord(Base):
    """Stores independent post-recovery verification evidence and outcome."""

    __tablename__ = "verifications"

    id = Column(Integer, primary_key=True, index=True)
    execution_id = Column(
        Integer, ForeignKey("executions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    incident_id = Column(
        Integer, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_id = Column(String(150), nullable=False)
    runbook_id = Column(String(50), nullable=False)
    runbook_version = Column(String(30), nullable=False)
    procedure = Column(String(100), nullable=False)
    status = Column(String(30), nullable=False, default="PENDING", index=True)
    pre_evidence_json = Column(Text, nullable=True)
    post_observations_json = Column(Text, nullable=True)
    samples_collected = Column(Integer, nullable=False, default=0)
    required_samples = Column(Integer, nullable=False, default=1)
    duration_ms = Column(Integer, nullable=True)
    failure_reason = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    completed_at = Column(DateTime(timezone=True), nullable=True)
