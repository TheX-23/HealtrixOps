"""Incident management REST endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.auth import AuthContext, require_admin, require_operator
from app.database import get_db
from app.models.audit import AuditLog
from app.schemas.common import ok
from app.schemas.execution import AuditLogResponse
from app.schemas.incident import IncidentCreate, IncidentResponse, IncidentUpdate
from app.services.incident_service import incident_service

router = APIRouter(prefix="/api/incidents", tags=["Incidents"])


@router.get("", dependencies=[Depends(require_operator)])
def list_incidents(
    severity: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    category: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    incidents = incident_service.list_incidents(
        db, severity=severity, status_filter=status_filter, category=category
    )
    data = [IncidentResponse.model_validate(i).model_dump(mode="json") for i in incidents]
    return ok(data=data, message="Incidents retrieved successfully")


@router.get("/{incident_id}", dependencies=[Depends(require_operator)])
def get_incident(incident_id: int, db: Session = Depends(get_db)):
    incident = incident_service.get_incident(db, incident_id)
    return ok(
        data=IncidentResponse.model_validate(incident).model_dump(mode="json"),
        message="Incident retrieved successfully",
    )


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_incident(
    payload: IncidentCreate,
    auth: AuthContext = Depends(require_operator),
    db: Session = Depends(get_db),
):
    incident = await incident_service.create_incident(db, payload, actor=auth.actor)
    return ok(
        data=IncidentResponse.model_validate(incident).model_dump(mode="json"),
        message="Incident created successfully",
    )


@router.patch("/{incident_id}")
async def update_incident(
    incident_id: int,
    payload: IncidentUpdate,
    auth: AuthContext = Depends(require_operator),
    db: Session = Depends(get_db),
):
    incident = await incident_service.update_incident(
        db, incident_id, payload, actor=auth.actor
    )
    return ok(
        data=IncidentResponse.model_validate(incident).model_dump(mode="json"),
        message="Incident updated successfully",
    )


@router.delete("/{incident_id}")
def delete_incident(
    incident_id: int,
    auth: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    incident_service.delete_incident(db, incident_id, actor=auth.actor)
    return ok(data={"id": incident_id}, message="Incident deleted successfully")


@router.get("/{incident_id}/audit-logs", dependencies=[Depends(require_admin)])
def get_incident_audit_logs(incident_id: int, db: Session = Depends(get_db)):
    incident_service.get_incident(db, incident_id)
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.incident_id == incident_id)
        .order_by(AuditLog.timestamp.desc())
        .all()
    )
    data = [AuditLogResponse.model_validate(log).model_dump(mode="json") for log in logs]
    return ok(data=data, message="Audit logs retrieved successfully")
