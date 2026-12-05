"""Runbook execution service with strict predefined runbook and approval enforcement."""

from datetime import datetime, timedelta, timezone
import json
from typing import Any, Dict, List, Optional, Set
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.config import settings
from app.models.audit import AuditLog
from app.models.execution import Approval, Execution
from app.models.incident import Incident
from app.models.ticket import Ticket
from app.schemas.execution import ExecutionCreate, ExecutionUpdate
from app.services.recovery_executor import recovery_executor
from app.services.runbook_integration_service import runbook_integration_service
from app.services.target_registry import target_registry
from app.services.verification_service import verification_service
from app.utils.logger import logger
from app.websocket.manager import manager

VALID_EXECUTION_TRANSITIONS: Dict[str, Set[str]] = {
    "PENDING": {"RUNNING", "AWAITING_APPROVAL", "FAILED", "REJECTED"},
    "AWAITING_APPROVAL": {"RUNNING", "REJECTED"},
    "RUNNING": {"SUCCESS", "FAILED"},
    "SUCCESS": set(),
    "FAILED": set(),
    "REJECTED": set(),
}


class ExecutionService:
    """Manages runbook execution lifecycle and security guardrails."""

    def reconcile_in_flight_on_startup(self, db: Session) -> int:
        """Mark interrupted RUNNING executions and IN_PROGRESS verifications as failed/unavailable on restart."""
        from app.models.verification import VerificationRecord

        now = datetime.now(timezone.utc)
        reconciled = 0
        for ex in db.query(Execution).filter(Execution.execution_status == "RUNNING").all():
            ex.execution_status = "FAILED"
            ex.error_reason = "INTERRUPTED_BY_RESTART"
            ex.completed_at = now
            inc = db.query(Incident).filter(Incident.id == ex.incident_id).first()
            if inc and inc.status == "EXECUTING":
                inc.status = "FAILED"
            db.add(
                AuditLog(
                    incident_id=ex.incident_id,
                    action="EXECUTION_INTERRUPTED_ON_RESTART",
                    actor="system",
                    details=f"Execution #{ex.id} was RUNNING during restart; marked FAILED for manual reconciliation.",
                )
            )
            reconciled += 1

        for ver in db.query(VerificationRecord).filter(VerificationRecord.status == "IN_PROGRESS").all():
            ver.status = "UNAVAILABLE"
            ver.failure_reason = "INTERRUPTED_BY_RESTART"
            ver.completed_at = now
            reconciled += 1

        if reconciled:
            db.commit()
        return reconciled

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
        target_id: Optional[str] = None,
    ) -> Execution:
        """
        Validate runbook ID, target eligibility, and parameters against authoritative registries.
        High-risk or approval-required runbooks are blocked until explicitly approved.
        """
        incident = db.query(Incident).filter(Incident.id == incident_id).first()
        if not incident:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Incident {incident_id} not found",
            )
        if incident.is_seeded:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Seeded demonstration incidents cannot be executed.",
            )

        runbook = runbook_integration_service.get_runbook(runbook_id)
        if not runbook:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown or unapproved runbook identifier '{runbook_id}'. Arbitrary commands are forbidden.",
            )
        if not runbook.enabled:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Runbook '{runbook.id}' is currently disabled and cannot be executed.",
            )

        validated_params = runbook_integration_service.validate_parameters(runbook, parameters)
        resolved_target = (
            target_id
            or validated_params.get("target_service")
            or validated_params.get("target_host")
            or incident.monitored_target
            or ""
        )
        if not resolved_target or resolved_target not in runbook.applicable_targets:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Target '{resolved_target or 'unspecified'}' is not applicable to runbook '{runbook.id}'.",
            )
        if not target_registry.is_eligible_for_action(resolved_target, runbook.action_identifier):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Target '{resolved_target}' is not eligible for action '{runbook.action_identifier}'.",
            )

        # Prevent duplicate active execution for the same incident
        active_exec = (
            db.query(Execution)
            .filter(
                Execution.incident_id == incident.id,
                Execution.execution_status.in_(["PENDING", "AWAITING_APPROVAL", "RUNNING"]),
            )
            .first()
        )
        if active_exec:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Incident {incident.id} already has an active execution (#{active_exec.id}).",
            )

        requires_approval = runbook.requires_approval or runbook.risk_level in ("HIGH", "CRITICAL")
        params_json = json.dumps(validated_params, sort_keys=True)

        if requires_approval:
            from app.services.approval_service import compute_approval_snapshot_hash

            execution = Execution(
                incident_id=incident.id,
                runbook_id=runbook.id,
                runbook_version=runbook.version,
                runbook_name=runbook.name,
                command=runbook.id,
                target_id=resolved_target,
                parameters_json=params_json,
                requested_by=requested_by,
                execution_mode=settings.RECOVERY_MODE,
                execution_status="AWAITING_APPROVAL",
                output="Blocked pending explicit administrator approval.",
            )
            db.add(execution)
            db.flush()

            req_action = f"{runbook.id}: {runbook.name}"
            snap_hash = compute_approval_snapshot_hash(
                execution_id=execution.id,
                incident_id=incident.id,
                runbook_id=runbook.id,
                runbook_version=runbook.version,
                target_id=resolved_target,
                parameters_json=params_json,
                risk_level=runbook.risk_level,
                requested_action=req_action,
            )
            approval = Approval(
                incident_id=incident.id,
                execution_id=execution.id,
                requested_action=req_action,
                runbook_id=runbook.id,
                runbook_version=runbook.version,
                target_id=resolved_target,
                parameters_json=params_json,
                requested_by=requested_by,
                approval_snapshot_hash=snap_hash,
                risk_level=runbook.risk_level,
                approval_status="PENDING",
                expires_at=datetime.now(timezone.utc)
                + timedelta(minutes=settings.APPROVAL_EXPIRY_MINUTES),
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

        # Low/Medium non-approval-gated runbook: execute immediately via controlled executor
        execution = Execution(
            incident_id=incident.id,
            runbook_id=runbook.id,
            runbook_version=runbook.version,
            runbook_name=runbook.name,
            command=runbook.id,
            target_id=resolved_target,
            parameters_json=params_json,
            requested_by=requested_by,
            execution_mode=settings.RECOVERY_MODE,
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

        return await self._dispatch_and_finalize(db, execution, incident, runbook, validated_params)

    def validate_approved_execution(self, db: Session, execution: Execution):
        """Execute a previously created execution record after explicit approval."""
        if execution.is_seeded or not execution.runbook_version or not execution.target_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Legacy or seeded execution records without validated target/version metadata cannot be executed.",
            )
        if execution.execution_status != "AWAITING_APPROVAL":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot execute execution #{execution.id} in status '{execution.execution_status}'.",
            )
        incident = db.query(Incident).filter(Incident.id == execution.incident_id).first()
        runbook = runbook_integration_service.get_runbook(execution.command)
        if not incident or not runbook or not runbook.enabled:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot execute: invalid incident or unregistered/disabled runbook.",
            )
        target_id = execution.target_id
        stored_params = json.loads(execution.parameters_json) if execution.parameters_json else {}
        for key in ("target_service", "target_host"):
            if key in runbook.allowed_parameters:
                stored_params.setdefault(key, target_id)
        params = runbook_integration_service.validate_parameters(runbook, stored_params)
        if target_id not in runbook.applicable_targets or not target_registry.is_eligible_for_action(
            target_id, runbook.action_identifier
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Target '{target_id}' is not eligible for action '{runbook.action_identifier}'.",
            )

        return incident, runbook, params

    async def execute_approved(self, db: Session, execution: Execution, actor: str) -> Execution:
        incident, runbook, params = self.validate_approved_execution(db, execution)

        execution.execution_status = "RUNNING"
        execution.approved_by = actor
        execution.started_at = datetime.now(timezone.utc)
        incident.status = "EXECUTING"
        db.add(
            AuditLog(
                incident_id=incident.id,
                action="APPROVED_EXECUTION_STARTED",
                actor=actor,
                details=f"Approved execution #{execution.id} for runbook {runbook.id} v{runbook.version} started",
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

        return await self._dispatch_and_finalize(db, execution, incident, runbook, params)

    async def _dispatch_and_finalize(
        self,
        db: Session,
        execution: Execution,
        incident: Incident,
        runbook,
        parameters: Optional[Dict[str, Any]],
    ) -> Execution:
        target_id = (
            execution.target_id
            or (parameters or {}).get("target_service")
            or (parameters or {}).get("target_host")
            or ""
        )
        result = await recovery_executor.execute(
            execution_id=execution.id,
            incident_id=incident.id,
            runbook=runbook,
            target_id=target_id,
            parameters=parameters or {},
        )

        execution.execution_status = result.get("execution_status", "FAILED")
        execution.execution_mode = result.get("execution_mode", settings.RECOVERY_MODE)
        execution.output = result.get("output", "")
        execution.error_reason = result.get("error_reason")
        execution.duration_ms = result.get("duration_ms")
        execution.completed_at = datetime.now(timezone.utc)

        if execution.execution_status == "SUCCESS":
            incident.status = "AWAITING_VERIFICATION"
            for ticket in db.query(Ticket).filter(Ticket.incident_id == incident.id).all():
                if ticket.status not in ("RESOLVED", "CLOSED"):
                    ticket.status = "IN_PROGRESS"
            audit_action = "EXECUTION_SUCCEEDED"
            audit_detail = (
                f"Execution #{execution.id} finished with status SUCCESS "
                f"(mode={execution.execution_mode}); awaiting independent recovery verification"
            )
        else:
            incident.status = "FAILED"
            audit_action = "EXECUTION_FAILED"
            audit_detail = (
                f"Execution #{execution.id} finished with status {execution.execution_status} "
                f"({execution.error_reason or 'error'})"
            )

        db.add(
            AuditLog(
                incident_id=incident.id,
                original_incident_id=incident.id,
                action=audit_action,
                actor="execution_engine",
                details=audit_detail,
            )
        )
        db.commit()
        db.refresh(execution)

        await manager.broadcast(
            "execution_completed" if execution.execution_status == "SUCCESS" else "execution_failed",
            {
                "execution_id": execution.id,
                "incident_id": incident.id,
                "execution_status": execution.execution_status,
                "execution_mode": execution.execution_mode,
                "awaiting_verification": execution.execution_status == "SUCCESS",
                "is_mock": result.get("is_mock", False),
            },
        )

        if execution.execution_status == "SUCCESS":
            await verification_service.verify_execution(db, execution, incident, runbook)
            db.refresh(execution)

        return execution

    async def create_execution_record(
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
        if not runbook.enabled:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Runbook '{runbook.id}' is disabled.",
            )

        if runbook.requires_approval or runbook.risk_level in ("HIGH", "CRITICAL"):
            return await self.request_execution(
                db, incident.id, runbook.id, requested_by=actor,
                parameters=payload.parameters, target_id=payload.target_id,
            )

        runbook_integration_service.validate_parameters(runbook, payload.parameters)
        initial_status = "PENDING"
        execution = Execution(
            incident_id=incident.id,
            runbook_name=payload.runbook_name or runbook.name,
            command=runbook.id,
            execution_status=initial_status,
        )
        db.add(execution)
        db.flush()

        db.add(
            AuditLog(
                incident_id=incident.id,
                action="EXECUTION_REGISTERED",
                actor=actor,
                details=f"Registered Execution #{execution.id} ({runbook.id}, status={initial_status})",
            )
        )
        db.commit()
        db.refresh(execution)
        return execution

    async def update_execution(
        self, db: Session, execution_id: int, payload: ExecutionUpdate, actor: str = "execution_engine"
    ) -> Execution:
        """Update execution results (e.g. callback from Member 4) with strict state machine enforcement."""
        execution = self.get_execution(db, execution_id)
        incident = db.query(Incident).filter(Incident.id == execution.incident_id).first()

        current_status = execution.execution_status
        target_status = payload.execution_status

        if target_status == current_status:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Execution {execution_id} is already in status '{current_status}'. Duplicate callbacks are rejected.",
            )

        # Prevent bypassing approval for AWAITING_APPROVAL executions
        if current_status == "AWAITING_APPROVAL" and target_status in ("RUNNING", "SUCCESS"):
            approved = (
                db.query(Approval)
                .filter(
                    Approval.execution_id == execution.id,
                    Approval.approval_status == "APPROVED",
                )
                .first()
            )
            if not approved:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Cannot mark execution as RUNNING or SUCCESS without an APPROVED approval record.",
                )

        allowed_next = VALID_EXECUTION_TRANSITIONS.get(current_status, set())
        if target_status not in allowed_next:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Illegal execution status transition: '{current_status}' -> '{target_status}'.",
            )

        execution.execution_status = target_status
        if payload.output is not None:
            execution.output = payload.output

        now = datetime.now(timezone.utc)
        if payload.execution_status == "RUNNING" and execution.started_at is None:
            execution.started_at = now
            if incident:
                incident.status = "EXECUTING"

        if target_status in ("SUCCESS", "FAILED", "REJECTED"):
            execution.completed_at = now
            if incident:
                if target_status == "SUCCESS":
                    # Callback SUCCESS cannot mark an incident or ticket RESOLVED without independent verification.
                    incident.status = "AWAITING_VERIFICATION"
                    for ticket in db.query(Ticket).filter(Ticket.incident_id == incident.id).all():
                        if ticket.status not in ("RESOLVED", "CLOSED"):
                            ticket.status = "IN_PROGRESS"
                elif target_status == "FAILED":
                    incident.status = "FAILED"

        db.add(
            AuditLog(
                incident_id=execution.incident_id,
                original_incident_id=execution.incident_id,
                action="EXECUTION_STATUS_UPDATED",
                actor=actor,
                details=f"Execution #{execution.id} updated to {execution.execution_status}",
            )
        )
        db.commit()
        db.refresh(execution)

        if target_status in ("SUCCESS", "FAILED"):
            await manager.broadcast(
                "execution_completed" if target_status == "SUCCESS" else "execution_failed",
                {
                    "execution_id": execution.id,
                    "incident_id": execution.incident_id,
                    "execution_status": execution.execution_status,
                    "awaiting_verification": target_status == "SUCCESS",
                },
            )

        return execution


execution_service = ExecutionService()
