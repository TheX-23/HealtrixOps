"""Incident lifecycle service, AI orchestration, and audit logging."""

from datetime import datetime, timezone
from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.execution import Approval, Execution
from app.models.incident import Incident
from app.models.ticket import Ticket
from app.schemas.incident import (
    AIAnalysisRequest,
    IncidentCreate,
    IncidentUpdate,
)
from app.services.ai_integration_service import ai_integration_service
from app.services.runbook_integration_service import runbook_integration_service
from app.services.ticket_service import ticket_service
from app.utils.logger import logger
from app.websocket.manager import manager


class IncidentService:
    """Manages incidents, automatic tickets, AI triage, and real-time events."""

    def list_incidents(
        self,
        db: Session,
        severity: Optional[str] = None,
        status_filter: Optional[str] = None,
        category: Optional[str] = None,
    ) -> List[Incident]:
        query = db.query(Incident)
        if severity:
            query = query.filter(Incident.severity == severity.upper())
        if status_filter:
            query = query.filter(Incident.status == status_filter.upper())
        if category:
            query = query.filter(Incident.category == category.upper())
        return query.order_by(Incident.created_at.desc()).all()

    def get_incident(self, db: Session, incident_id: int) -> Incident:
        incident = db.query(Incident).filter(Incident.id == incident_id).first()
        if not incident:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Incident {incident_id} not found",
            )
        return incident

    async def create_incident(
        self, db: Session, payload: IncidentCreate, actor: str = "system"
    ) -> Incident:
        incident = Incident(
            title=payload.title,
            description=payload.description,
            source=payload.source,
            category=payload.category,
            severity=payload.severity,
            status="DETECTED",
        )
        db.add(incident)
        db.flush()

        # Automatically create an associated ticket
        ticket_service.create_auto_ticket_for_incident(db, incident)

        db.add(
            AuditLog(
                incident_id=incident.id,
                action="INCIDENT_CREATED",
                actor=actor,
                details=f"Incident '{incident.title}' created from source '{incident.source}'",
            )
        )
        db.commit()
        db.refresh(incident)

        logger.info(
            "Incident created",
            extra={"extra_data": {"incident_id": incident.id, "severity": incident.severity}},
        )

        await manager.broadcast(
            "incident_created",
            {
                "incident_id": incident.id,
                "title": incident.title,
                "severity": incident.severity,
                "status": incident.status,
            },
        )

        if payload.auto_analyze:
            incident = await self.run_ai_analysis(
                db=db,
                incident=incident,
                logs=payload.logs or "",
                metrics=payload.metrics or {},
            )

        return incident

    async def run_ai_analysis(
        self,
        db: Session,
        incident: Incident,
        logs: str = "",
        metrics: Optional[dict] = None,
    ) -> Incident:
        """Forward incident to Member 3's AI module and update diagnosis + approval state."""
        previous_severity = incident.severity
        incident.status = "ANALYZING"
        db.commit()

        ai_request = AIAnalysisRequest(
            incident_id=incident.id,
            title=incident.title,
            description=incident.description,
            logs=logs,
            metrics=metrics or {},
        )
        analysis = await ai_integration_service.analyze_incident(ai_request)

        incident.category = analysis.category
        incident.severity = analysis.severity
        incident.root_cause = analysis.root_cause
        incident.recommended_action = analysis.recommended_action
        incident.status = "AWAITING_APPROVAL" if analysis.requires_approval else "DIAGNOSED"

        # Keep auto-created ticket priority synced
        ticket = db.query(Ticket).filter(Ticket.incident_id == incident.id).first()
        if ticket:
            ticket.priority = incident.severity
            if analysis.requires_approval:
                ticket.status = "AWAITING_APPROVAL"

        db.add(
            AuditLog(
                incident_id=incident.id,
                action="AI_ANALYSIS_COMPLETED",
                actor="ai_module" if not analysis.is_mock else "mock_ai_module",
                details=(
                    f"Category={analysis.category}, Severity={analysis.severity}, "
                    f"Runbook={analysis.runbook_id}, RequiresApproval={analysis.requires_approval}"
                ),
            )
        )

        approval_obj: Optional[Approval] = None
        if analysis.requires_approval and analysis.runbook_id:
            runbook = runbook_integration_service.get_runbook(analysis.runbook_id)
            if runbook:
                execution = Execution(
                    incident_id=incident.id,
                    runbook_name=runbook.name,
                    command=runbook.id,
                    execution_status="AWAITING_APPROVAL",
                    output="Pending administrator approval before execution.",
                )
                db.add(execution)
                db.flush()

                approval_obj = Approval(
                    incident_id=incident.id,
                    execution_id=execution.id,
                    requested_action=f"{runbook.id}: {runbook.name}",
                    risk_level=analysis.risk_level,
                    approval_status="PENDING",
                )
                db.add(approval_obj)
                db.flush()

                db.add(
                    AuditLog(
                        incident_id=incident.id,
                        action="APPROVAL_REQUESTED",
                        actor="system",
                        details=f"Approval #{approval_obj.id} requested for runbook {runbook.id} (risk={analysis.risk_level})",
                    )
                )

        db.commit()
        db.refresh(incident)

        if incident.severity != previous_severity:
            await manager.broadcast(
                "incident_severity_changed",
                {
                    "incident_id": incident.id,
                    "previous_severity": previous_severity,
                    "severity": incident.severity,
                },
            )

        await manager.broadcast(
            "ai_analysis_completed",
            {
                "incident_id": incident.id,
                "category": incident.category,
                "severity": incident.severity,
                "status": incident.status,
                "root_cause": incident.root_cause,
                "recommended_action": incident.recommended_action,
                "is_mock_ai": analysis.is_mock,
            },
        )

        if approval_obj:
            await manager.broadcast(
                "approval_requested",
                {
                    "approval_id": approval_obj.id,
                    "incident_id": incident.id,
                    "execution_id": approval_obj.execution_id,
                    "requested_action": approval_obj.requested_action,
                    "risk_level": approval_obj.risk_level,
                },
            )

        return incident

    async def update_incident(
        self, db: Session, incident_id: int, payload: IncidentUpdate, actor: str = "operator"
    ) -> Incident:
        incident = self.get_incident(db, incident_id)
        previous_severity = incident.severity
        previous_status = incident.status

        update_data = payload.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(incident, field, value)

        if payload.status == "RESOLVED" and incident.resolved_at is None:
            incident.resolved_at = datetime.now(timezone.utc)
            # Also resolve linked open tickets
            for ticket in incident.tickets:
                if ticket.status != "CLOSED":
                    ticket.status = "RESOLVED"

        db.add(
            AuditLog(
                incident_id=incident.id,
                action="INCIDENT_UPDATED",
                actor=actor,
                details=f"Updated fields: {list(update_data.keys())}",
            )
        )
        db.commit()
        db.refresh(incident)

        if incident.severity != previous_severity:
            await manager.broadcast(
                "incident_severity_changed",
                {
                    "incident_id": incident.id,
                    "previous_severity": previous_severity,
                    "severity": incident.severity,
                },
            )

        if incident.status == "RESOLVED" and previous_status != "RESOLVED":
            await manager.broadcast(
                "incident_resolved",
                {
                    "incident_id": incident.id,
                    "status": incident.status,
                    "resolved_at": incident.resolved_at.isoformat() if incident.resolved_at else None,
                },
            )

        return incident

    def delete_incident(self, db: Session, incident_id: int, actor: str = "operator") -> None:
        incident = self.get_incident(db, incident_id)

        # Safety check: do not delete an incident while an execution is actively running
        if incident.status == "EXECUTING":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot delete an incident while a runbook execution is in progress.",
            )

        running_exec = (
            db.query(Execution)
            .filter(Execution.incident_id == incident.id, Execution.execution_status == "RUNNING")
            .first()
        )
        if running_exec:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot delete incident with an active RUNNING execution.",
            )

        # Log deletion at system level (incident_id=None so log survives cascade delete)
        db.add(
            AuditLog(
                incident_id=None,
                action="INCIDENT_DELETED",
                actor=actor,
                details=f"Deleted Incident #{incident.id} ('{incident.title}', status={incident.status})",
            )
        )
        db.delete(incident)
        db.commit()


incident_service = IncidentService()
