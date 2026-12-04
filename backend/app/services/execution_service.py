"""Runbook execution service with strict predefined runbook and approval enforcement."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.execution import Approval, Execution
from app.models.incident import Incident
from app.models.ticket import Ticket
from app.schemas.execution import ExecutionCreate, ExecutionUpdate
from app.services.runbook_integration_service import runbook_integration_service
from app.utils.logger import logger
from app.websocket.manager import manager


class ExecutionService:
    """Manages runbook execution lifecycle and security guardrails."""

    def list_executions(
        self,
        db: Session,
        incident_id: Optional[int] = None,
        status_filter: Optional[str] = None,
    ) -> List[Execution]:
        query = db.query(Execution)
        if incident_id is not None:
            query = query.filter(Execution.incident_id == incident_id)
        if status_filter:
            query = query.filter(Execution.execution_status == status_filter.upper())
        return query.order_by(Execution.id.desc()).all()

    def get_execution(self, db: Session, execution_id: int) -> Execution:
        execution = db.query(Execution).filter(Execution.id == execution_id).first()
        if not execution:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Execution {execution_id} not found",
            )
        return execution

    async def request_execution(
        self,
        db: Session,
        incident_id: int,
        runbook_id: str,
        requested_by: str = "operator",
        parameters: Optional[Dict[str, Any]] = None,
    ) -> Execution:
        """
        Validate runbook ID against predefined registry.
        High-risk or approval-required runbooks are blocked until explicitly approved.
        """
        incident = db.query(Incident).filter(Incident.id == incident_id).first()
        if not incident:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Incident {incident_id} not found",
            )

        runbook = runbook_integration_service.get_runbook(runbook_id)
        if not runbook:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown or unapproved runbook identifier '{runbook_id}'. Arbitrary commands are forbidden.",
            )

        requires_approval = runbook.requires_approval or runbook.risk_level in ("HIGH", "CRITICAL")

        if requires_approval:
            execution = Execution(
                incident_id=incident.id,
                runbook_name=runbook.name,
                command=runbook.id,
                execution_status="AWAITING_APPROVAL",
                output="Blocked pending explicit administrator approval.",
            )
            db.add(execution)
            db.flush()

            approval = Approval(
                incident_id=incident.id,
                execution_id=execution.id,
                requested_action=f"{runbook.id}: {runbook.name}",
                risk_level=runbook.risk_level,
                approval_status="PENDING",
            )
            db.add(approval)
            db.flush()

            incident.status = "AWAITING_APPROVAL"
            db.add(
                AuditLog(
                    incident_id=incident.id,
                    action="EXECUTION_BLOCKED_FOR_APPROVAL",
                    actor=requested_by,
                    details=f"Execution #{execution.id} for {runbook.id} requires approval (Approval #{approval.id})",
                )
            )
            db.commit()
            db.refresh(execution)

            await manager.broadcast(
                "approval_requested",
                {
                    "approval_id": approval.id,
                    "incident_id": incident.id,
                    "execution_id": execution.id,
                    "requested_action": approval.requested_action,
                    "risk_level": approval.risk_level,
                },
            )
            return execution

        # Low/Medium non-approval-gated runbook: execute immediately via integration
        execution = Execution(
            incident_id=incident.id,
            runbook_name=runbook.name,
            command=runbook.id,
            execution_status="RUNNING",
            started_at=datetime.now(timezone.utc),
        )
        db.add(execution)
        incident.status = "EXECUTING"
        db.add(
            AuditLog(
                incident_id=incident.id,
                action="EXECUTION_STARTED",
                actor=requested_by,
                details=f"Started runbook {runbook.id} ({runbook.name})",
            )
        )
        db.commit()
        db.refresh(execution)

        await manager.broadcast(
            "execution_started",
            {
                "execution_id": execution.id,
                "incident_id": incident.id,
                "runbook_id": runbook.id,
                "runbook_name": runbook.name,
            },
        )

        return await self._dispatch_and_finalize(db, execution, incident, runbook, parameters)

    async def execute_approved(self, db: Session, execution: Execution, actor: str) -> Execution:
        """Execute a previously created execution record after explicit approval."""
        incident = db.query(Incident).filter(Incident.id == execution.incident_id).first()
        runbook = runbook_integration_service.get_runbook(execution.command)
        if not incident or not runbook:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot execute: invalid incident or unregistered runbook.",
            )

        execution.execution_status = "RUNNING"
        execution.started_at = datetime.now(timezone.utc)
        incident.status = "EXECUTING"
        db.add(
            AuditLog(
                incident_id=incident.id,
                action="APPROVED_EXECUTION_STARTED",
                actor=actor,
                details=f"Approved execution #{execution.id} for runbook {runbook.id} started",
            )
        )
        db.commit()
        db.refresh(execution)

        await manager.broadcast(
            "execution_started",
            {
                "execution_id": execution.id,
                "incident_id": incident.id,
                "runbook_id": runbook.id,
                "runbook_name": runbook.name,
            },
        )

        return await self._dispatch_and_finalize(db, execution, incident, runbook, None)

    async def _dispatch_and_finalize(
        self,
        db: Session,
        execution: Execution,
        incident: Incident,
        runbook,
        parameters: Optional[Dict[str, Any]],
    ) -> Execution:
        result = await runbook_integration_service.dispatch_execution(
            execution_id=execution.id,
            incident_id=incident.id,
            runbook=runbook,
            parameters=parameters,
        )

        execution.execution_status = result.get("execution_status", "FAILED")
        execution.output = result.get("output", "")
        execution.completed_at = datetime.now(timezone.utc)

        if execution.execution_status == "SUCCESS":
            incident.status = "RESOLVED"
            incident.resolved_at = datetime.now(timezone.utc)
            for ticket in db.query(Ticket).filter(Ticket.incident_id == incident.id).all():
                if ticket.status != "CLOSED":
                    ticket.status = "RESOLVED"
            audit_action = "EXECUTION_SUCCEEDED"
        else:
            incident.status = "FAILED"
            audit_action = "EXECUTION_FAILED"

        db.add(
            AuditLog(
                incident_id=incident.id,
                action=audit_action,
                actor="execution_engine",
                details=f"Execution #{execution.id} finished with status {execution.execution_status}",
            )
        )
        db.commit()
        db.refresh(execution)

        logger.info(
            "Execution completed",
            extra={
                "extra_data": {
                    "execution_id": execution.id,
                    "incident_id": incident.id,
                    "status": execution.execution_status,
                }
            },
        )

        await manager.broadcast(
            "execution_completed" if execution.execution_status == "SUCCESS" else "execution_failed",
            {
                "execution_id": execution.id,
                "incident_id": incident.id,
                "execution_status": execution.execution_status,
                "is_mock": result.get("is_mock", False),
            },
        )

        if incident.status == "RESOLVED":
            await manager.broadcast(
                "incident_resolved",
                {
                    "incident_id": incident.id,
                    "status": incident.status,
                    "resolved_at": incident.resolved_at.isoformat() if incident.resolved_at else None,
                },
            )

        return execution

    def create_execution_record(
        self, db: Session, payload: ExecutionCreate, actor: str = "system"
    ) -> Execution:
        """Register an execution request via /api/executions."""
        incident = db.query(Incident).filter(Incident.id == payload.incident_id).first()
        if not incident:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Incident {payload.incident_id} not found",
            )

        runbook_id = payload.runbook_id
        if not runbook_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="runbook_id is required and must match a registered predefined runbook.",
            )

        runbook = runbook_integration_service.get_runbook(runbook_id)
        if not runbook:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unregistered runbook_id '{runbook_id}'.",
            )

        requires_approval = runbook.requires_approval or runbook.risk_level in ("HIGH", "CRITICAL")
        initial_status = "AWAITING_APPROVAL" if requires_approval else "PENDING"

        execution = Execution(
            incident_id=incident.id,
            runbook_name=payload.runbook_name or runbook.name,
            command=runbook.id,
            execution_status=initial_status,
        )
        db.add(execution)
        db.flush()

        if requires_approval:
            db.add(
                Approval(
                    incident_id=incident.id,
                    execution_id=execution.id,
                    requested_action=f"{runbook.id}: {runbook.name}",
                    risk_level=runbook.risk_level,
                    approval_status="PENDING",
                )
            )
            incident.status = "AWAITING_APPROVAL"

        db.add(
            AuditLog(
                incident_id=incident.id,
                action="EXECUTION_REGISTERED",
                actor=payload.requested_by or actor,
                details=f"Registered Execution #{execution.id} ({runbook.id}, status={initial_status})",
            )
        )
        db.commit()
        db.refresh(execution)
        return execution

    async def update_execution(
        self, db: Session, execution_id: int, payload: ExecutionUpdate, actor: str = "execution_engine"
    ) -> Execution:
        """Update execution results (e.g. callback from Member 4)."""
        execution = self.get_execution(db, execution_id)
        incident = db.query(Incident).filter(Incident.id == execution.incident_id).first()

        # Prevent bypassing approval for AWAITING_APPROVAL executions
        if execution.execution_status == "AWAITING_APPROVAL" and payload.execution_status in (
            "RUNNING",
            "SUCCESS",
        ):
            pending_approval = (
                db.query(Approval)
                .filter(
                    Approval.execution_id == execution.id,
                    Approval.approval_status == "PENDING",
                )
                .first()
            )
            if pending_approval:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Cannot mark execution as RUNNING or SUCCESS while approval is PENDING.",
                )

        execution.execution_status = payload.execution_status
        if payload.output is not None:
            execution.output = payload.output

        now = datetime.now(timezone.utc)
        if payload.execution_status == "RUNNING" and execution.started_at is None:
            execution.started_at = now
            if incident:
                incident.status = "EXECUTING"

        if payload.execution_status in ("SUCCESS", "FAILED", "REJECTED"):
            execution.completed_at = now
            if incident:
                if payload.execution_status == "SUCCESS":
                    incident.status = "RESOLVED"
                    incident.resolved_at = now
                    for ticket in db.query(Ticket).filter(Ticket.incident_id == incident.id).all():
                        if ticket.status != "CLOSED":
                            ticket.status = "RESOLVED"
                elif payload.execution_status == "FAILED":
                    incident.status = "FAILED"

        db.add(
            AuditLog(
                incident_id=execution.incident_id,
                action="EXECUTION_STATUS_UPDATED",
                actor=actor,
                details=f"Execution #{execution.id} updated to {execution.execution_status}",
            )
        )
        db.commit()
        db.refresh(execution)

        if payload.execution_status in ("SUCCESS", "FAILED"):
            await manager.broadcast(
                "execution_completed" if payload.execution_status == "SUCCESS" else "execution_failed",
                {
                    "execution_id": execution.id,
                    "incident_id": execution.incident_id,
                    "execution_status": execution.execution_status,
                },
            )
        if payload.execution_status == "SUCCESS" and incident:
            await manager.broadcast(
                "incident_resolved",
                {
                    "incident_id": incident.id,
                    "status": incident.status,
                    "resolved_at": incident.resolved_at.isoformat() if incident.resolved_at else None,
                },
            )

        return execution


execution_service = ExecutionService()
