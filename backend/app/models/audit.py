"""AuditLog ORM model."""

from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, event
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AuditLog(Base):
    """Immutable audit trail for incident, approval, and execution actions."""

    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    incident_id = Column(
        Integer, ForeignKey("incidents.id", ondelete="SET NULL"), nullable=True, index=True
    )
    original_incident_id = Column(Integer, nullable=True, index=True)
    action = Column(String(100), nullable=False, index=True)
    actor = Column(String(100), nullable=False)
    details = Column(Text, nullable=True)
    timestamp = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    incident = relationship("Incident", back_populates="audit_logs")


@event.listens_for(AuditLog, "before_insert")
def _capture_original_incident_id(_mapper, _connection, target: AuditLog) -> None:
    if target.original_incident_id is None and target.incident_id is not None:
        target.original_incident_id = target.incident_id
