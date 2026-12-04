"""Incident lifecycle service, AI orchestration, and audit logging."""

from datetime import datetime, timezone
import json
from typing import Dict, List, Optional, Set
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
from app.services.target_registry import target_registry
from app.services.ticket_service import ticket_service
from app.utils.logger import logger
from app.websocket.manager import manager

VALID_INCIDENT_PATCH_TRANSITIONS: Dict[str, Set[str]] = {
    "DETECTED": {"ANALYZING", "DIAGNOSED", "AWAITING_APPROVAL", "FAILED"},
    "ANALYZING": {"DIAGNOSED", "AWAITING_APPROVAL", "FAILED"},
    "DIAGNOSED": {"AWAITING_APPROVAL", "EXECUTING", "FAILED"},
    "AWAITING_APPROVAL": {"DIAGNOSED", "EXECUTING", "FAILED"},
    "EXECUTING": {"FAILED"},
    "AWAITING_VERIFICATION": {"ANALYZING", "DIAGNOSED", "AWAITING_APPROVAL", "FAILED"},
    "FAILED": {"ANALYZING", "DIAGNOSED", "AWAITING_APPROVAL"},
    "RESOLVED": set(),
}


class IncidentService:
    """Manages incidents, automatic tickets, AI triage, and real-time events."""

    def __init__(self) -> None:
        self._analyzing_incident_ids: Set[int] = set()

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
            monitored_target=payload.monitored_target,
            category=payload.category,
            severity=payload.severity,
            original_severity=payload.severity,
            effective_severity=payload.severity,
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
        """Forward incident to the AI module and persist validated diagnosis + approval state."""
        if incident.id in self._analyzing_incident_ids or incident.analysis_status == "ANALYZING":
            logger.info(
                "Skipping duplicate AI analysis job for incident",
                extra={"extra_data": {"incident_id": incident.id}},
            )
            return incident

        self._analyzing_incident_ids.add(incident.id)
        try:
            previous_severity = incident.severity
            incident.status = "ANALYZING"
            incident.analysis_status = "ANALYZING"
            db.commit()

            ai_request = AIAnalysisRequest(
                incident_id=incident.id,
                title=incident.title,
                description=incident.description,
                logs=logs,
                metrics=metrics or {},
            )
            try:
                analysis = await ai_integration_service.analyze_incident(ai_request)
            except Exception as exc:
                incident.analysis_status = "FAILED"
                incident.status = "DIAGNOSED"
                db.add(
                    AuditLog(
                        incident_id=incident.id,
                        action="AI_ANALYSIS_FAILED",
                        actor="ai_integration",
                        details=f"AI analysis failed: {type(exc).__name__}",
                    )
                )
                db.commit()
                db.refresh(incident)
                return incident

            # Enforce authoritative backend runbook metadata; AI cannot downgrade risk or bypass approval
            authoritative_runbook = (
                runbook_integration_service.get_runbook(analysis.runbook_id)
                if analysis.runbook_id
                else None
            )
            if authoritative_runbook and not getattr(authoritative_runbook, "enabled", True):
                authoritative_runbook = None

            # Target-aware runbook validation: never map a host or incompatible target to a demo runbook
            canonical_target = incident.monitored_target
            if authoritative_runbook and canonical_target:
                trusted = target_registry.get_target(canonical_target)
                if (
                    not trusted
                    or not trusted.execution_eligible
                    or canonical_target not in authoritative_runbook.applicable_targets
                ):
                    authoritative_runbook = None

            effective_runbook_id = authoritative_runbook.id if authoritative_runbook else None
            effective_runbook_version = (
                getattr(authoritative_runbook, "version", None) if authoritative_runbook else None
            )
            effective_risk_level = (
                authoritative_runbook.risk_level if authoritative_runbook else analysis.risk_level
            )
            effective_requires_approval = (
                (
                    authoritative_runbook.requires_approval
                    or authoritative_runbook.risk_level in ("HIGH", "CRITICAL")
                )
                if authoritative_runbook
                else True
            )

            validated_params: Dict = {}
            if authoritative_runbook and analysis.recommended_parameters:
                try:
                    validated_params = runbook_integration_service.validate_parameters(
                        authoritative_runbook, analysis.recommended_parameters
                    )
                except HTTPException:
                    validated_params = {}

            # Preserve authoritative monitoring severity; AI cannot silently downgrade it
            severity_rank = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}
            orig_sev = incident.original_severity or incident.severity or "MEDIUM"
            ai_sev = analysis.severity
            effective_sev = (
                ai_sev
                if severity_rank.get(ai_sev, 0) > severity_rank.get(orig_sev, 0)
                else orig_sev
            )

            incident.category = analysis.category
            incident.ai_severity = ai_sev
            incident.effective_severity = effective_sev
            incident.severity = effective_sev
            incident.root_cause = analysis.root_cause
            incident.recommended_action = analysis.recommended_action
            incident.status = (
                "AWAITING_APPROVAL"
                if (effective_requires_approval and authoritative_runbook)
                else "DIAGNOSED"
            )
            incident.analysis_status = "COMPLETED"
            incident.analysis_confidence = str(analysis.confidence)
            incident.recommended_runbook_id = effective_runbook_id
            incident.recommended_runbook_version = effective_runbook_version
            incident.analysis_provider = analysis.provider or ("mock_backend" if analysis.is_mock else "ai_module")
            incident.analysis_model = analysis.model_used
            incident.analysis_fallback_used = 1 if (analysis.fallback_used or analysis.is_mock) else 0
            incident.analyzed_at = datetime.now(timezone.utc)
            incident.analysis_json = json.dumps(
                {
                    "summary": analysis.summary,
                    "evidence": analysis.evidence,
                    "alternative_causes": analysis.alternative_causes,
                    "explanation": analysis.explanation,
                    "recommended_parameters": validated_params,
                    "risk_level": effective_risk_level,
                    "requires_approval": effective_requires_approval,
                    "is_mock": analysis.is_mock,
                    "latency_ms": analysis.latency_ms,
                }
            )

            # Keep auto-created ticket priority synced
            ticket = db.query(Ticket).filter(Ticket.incident_id == incident.id).first()
            if ticket:
                ticket.priority = incident.severity
                if effective_requires_approval and authoritative_runbook:
                    ticket.status = "AWAITING_APPROVAL"

            db.add(
                AuditLog(
                    incident_id=incident.id,
                    action="AI_ANALYSIS_COMPLETED",
                    actor="ai_module" if not analysis.is_mock else "mock_ai_module",
                    details=(
                        f"Category={analysis.category}, Severity={analysis.severity}, "
                        f"Provider={incident.analysis_provider}, Runbook={effective_runbook_id}, "
                        f"RequiresApproval={effective_requires_approval}"
                    ),
                )
            )

            if authoritative_runbook:
                db.add(
                    AuditLog(
                        incident_id=incident.id,
                        action="RUNBOOK_RECOMMENDED",
                        actor="system",
                        details=(
                            f"Recommended runbook {authoritative_runbook.id} (v{effective_runbook_version or '1.0'}), "
                            f"risk={effective_risk_level}, requires_approval={effective_requires_approval}"
                        ),
                    )
                )

            approval_obj: Optional[Approval] = None
            if effective_requires_approval and authoritative_runbook:
                from app.services.approval_service import compute_approval_snapshot_hash

                params_json = json.dumps(validated_params, sort_keys=True)
                execution = Execution(
                    incident_id=incident.id,
                    runbook_id=authoritative_runbook.id,
                    runbook_version=effective_runbook_version,
                    runbook_name=authoritative_runbook.name,
                    command=authoritative_runbook.id,
                    target_id=canonical_target,
                    parameters_json=params_json,
                    requested_by="ai_triage",
                    execution_status="AWAITING_APPROVAL",
                    output="Pending administrator approval before execution.",
                )
                db.add(execution)
                db.flush()

                req_action = f"{authoritative_runbook.id}: {authoritative_runbook.name}"
                snap_hash = compute_approval_snapshot_hash(
                    execution_id=execution.id,
                    incident_id=incident.id,
                    runbook_id=authoritative_runbook.id,
                    runbook_version=effective_runbook_version or "1.1.0",
                    target_id=canonical_target or "",
                    parameters_json=params_json,
                    risk_level=effective_risk_level,
                    requested_action=req_action,
                )
                approval_obj = Approval(
                    incident_id=incident.id,
                    execution_id=execution.id,
                    requested_action=req_action,
                    runbook_id=authoritative_runbook.id,
                    runbook_version=effective_runbook_version,
                    target_id=canonical_target,
                    parameters_json=params_json,
                    requested_by="ai_triage",
                    approval_snapshot_hash=snap_hash,
                    risk_level=effective_risk_level,
                    approval_status="PENDING",
                )
                db.add(approval_obj)
                db.flush()

                db.add(
                    AuditLog(
                        incident_id=incident.id,
                        action="APPROVAL_REQUESTED",
                        actor="system",
                        details=(
                            f"Approval #{approval_obj.id} requested for runbook "
                            f"{authoritative_runbook.id} (risk={effective_risk_level})"
                        ),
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
                    "recommended_runbook_id": incident.recommended_runbook_id,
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
        finally:
            self._analyzing_incident_ids.discard(incident.id)

    async def update_incident(
        self, db: Session, incident_id: int, payload: IncidentUpdate, actor: str = "operator"
    ) -> Incident:
        incident = self.get_incident(db, incident_id)
        previous_severity = incident.severity
        previous_status = incident.status

        update_data = payload.model_dump(exclude_unset=True)

        if "status" in update_data and update_data["status"] is not None:
            target_status = update_data["status"]
            if target_status == "RESOLVED" and previous_status != "RESOLVED":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Incidents cannot be manually marked RESOLVED; resolution requires verified recovery.",
                )
            if target_status != previous_status:
                allowed = VALID_INCIDENT_PATCH_TRANSITIONS.get(previous_status, set())
                if target_status not in allowed:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"Illegal incident status transition: '{previous_status}' -> '{target_status}'.",
                    )

        for field, value in update_data.items():
            setattr(incident, field, value)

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

        # Preserve existing audit history for this incident without modifying historical details
        existing_logs = db.query(AuditLog).filter(AuditLog.incident_id == incident.id).all()
        for log in existing_logs:
            if log.original_incident_id is None:
                log.original_incident_id = incident.id
            log.incident_id = None

        # Log deletion as a separate immutable audit event (incident_id=None so it survives deletion)
        db.add(
            AuditLog(
                incident_id=None,
                original_incident_id=incident.id,
                action="INCIDENT_DELETED",
                actor=actor,
                details=f"Deleted Incident #{incident.id} ('{incident.title}', status={incident.status})",
            )
        )
        db.delete(incident)
        db.commit()


incident_service = IncidentService()
