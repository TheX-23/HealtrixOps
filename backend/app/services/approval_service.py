"""Approval workflow service for high-risk runbook executions (Phase 6)."""

from datetime import datetime, timedelta, timezone
import hashlib
import json
from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy import update
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.models.audit import AuditLog
from app.models.execution import Approval, Execution
from app.models.incident import Incident
from app.models.ticket import Ticket
from app.services.execution_service import execution_service
from app.services.runbook_integration_service import runbook_integration_service
from app.websocket.manager import manager


def compute_approval_snapshot_hash(
    execution_id: int,
    incident_id: int,
    runbook_id: str,
    runbook_version: str,
    target_id: str,
    parameters_json: str,
    risk_level: str,
    requested_action: str,
) -> str:
    payload = json.dumps(
        {
            "execution_id": execution_id,
            "incident_id": incident_id,
            "runbook_id": runbook_id,
            "runbook_version": runbook_version,
            "target_id": target_id,
            "parameters_json": parameters_json,
            "risk_level": risk_level,
            "requested_action": requested_action,
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class ApprovalService:
    """Manages human-in-the-loop approvals with immutable snapshots and expiry."""

    def list_approvals(
        self, db: Session, status_filter: Optional[str] = None
    ) -> List[Approval]:
        query = db.query(Approval).options(joinedload(Approval.incident), joinedload(Approval.execution))
        if status_filter:
            query = query.filter(Approval.approval_status == status_filter.upper())
        return query.order_by(Approval.created_at.desc()).all()

    def get_approval(self, db: Session, approval_id: int) -> Approval:
        approval = db.query(Approval).filter(Approval.id == approval_id).first()
        if not approval:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Approval {approval_id} not found",
            )
        return approval

    @staticmethod
    def _transition_pending(db: Session, approval: Approval, **values) -> None:
        result = db.execute(
            update(Approval)
            .where(Approval.id == approval.id, Approval.approval_status == "PENDING")
            .values(**values)
        )
        if result.rowcount != 1:
            db.rollback()
            raise HTTPException(status_code=409, detail="This approval has already been decided.")

    @staticmethod
    def _review_comment(comment: Optional[str]) -> str:
        if not comment or not comment.strip():
            raise HTTPException(status_code=422, detail="A review comment is required.")
        return comment.strip()

    async def approve(
        self, db: Session, approval_id: int, actor: str, comment: Optional[str] = None
    ) -> Approval:
        approval = self.get_approval(db, approval_id)
        if approval.is_seeded or not approval.approval_snapshot_hash or not approval.runbook_version:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Legacy or seeded approvals without snapshot integrity metadata cannot be executed.",
            )
        if approval.approval_status != "PENDING":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Approval {approval_id} is already {approval.approval_status}",
            )

        now = datetime.now(timezone.utc)
        if approval.expires_at:
            exp = approval.expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if now > exp:
                self._transition_pending(db, approval, approval_status="EXPIRED")
                db.add(
                    AuditLog(
                        incident_id=approval.incident_id,
                        action="APPROVAL_EXPIRED",
                        actor="system",
                        details=f"Approval #{approval.id} expired before decision.",
                    )
                )
                db.commit()
                await manager.broadcast("approval_expired", {"approval_id": approval.id, "incident_id": approval.incident_id})
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Approval {approval_id} has expired.",
                )

        execution = approval.execution
        if execution is None:
            raise HTTPException(status_code=409, detail="The linked execution is unavailable.")
        if approval.approval_snapshot_hash:
            current_hash = compute_approval_snapshot_hash(
                execution_id=execution.id,
                incident_id=execution.incident_id,
                runbook_id=execution.runbook_id or execution.command,
                runbook_version=execution.runbook_version or "1.1.0",
                target_id=execution.target_id or "",
                parameters_json=execution.parameters_json or "{}",
                risk_level=approval.risk_level,
                requested_action=approval.requested_action,
            )
            if current_hash != approval.approval_snapshot_hash:
                self._transition_pending(db, approval, approval_status="INVALIDATED")
                db.commit()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Approval invalidated because execution parameters, target, or runbook version changed.",
                )

            runbook = runbook_integration_service.get_runbook(execution.command)
            if runbook and approval.runbook_version and runbook.version != approval.runbook_version:
                self._transition_pending(db, approval, approval_status="INVALIDATED")
                db.commit()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Approval invalidated due to runbook version update.",
                )

        comment = self._review_comment(comment)
        execution_service.validate_approved_execution(db, execution)
        self._transition_pending(
            db, approval, approval_status="APPROVED", approved_by=actor,
            decision_comment=comment, approved_at=now,
        )

        db.add(
            AuditLog(
                incident_id=approval.incident_id,
                action="APPROVAL_GRANTED",
                actor=actor,
                details=f"Approval #{approval.id} approved for '{approval.requested_action}'"
                + (f" ({comment})" if comment else ""),
            )
        )
        db.commit()
        db.refresh(approval)

        await manager.broadcast(
            "approval_granted",
            {
                "approval_id": approval.id,
                "incident_id": approval.incident_id,
                "approved_by": actor,
            },
        )

        await execution_service.execute_approved(db, execution, actor=actor)

        return approval

    async def reject(
        self, db: Session, approval_id: int, actor: str, comment: Optional[str] = None
    ) -> Approval:
        approval = self.get_approval(db, approval_id)
        if approval.approval_status != "PENDING":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Approval {approval_id} is already {approval.approval_status}",
            )

        now = datetime.now(timezone.utc)
        comment = self._review_comment(comment)
        self._transition_pending(
            db, approval, approval_status="REJECTED", approved_by=actor,
            decision_comment=comment, approved_at=now,
        )

        if approval.execution_id:
            execution = db.query(Execution).filter(Execution.id == approval.execution_id).first()
            if execution and execution.execution_status in ("PENDING", "AWAITING_APPROVAL"):
                execution.execution_status = "REJECTED"
                execution.completed_at = now
                execution.output = f"Rejected by {actor}" + (f": {comment}" if comment else "")

        incident = db.query(Incident).filter(Incident.id == approval.incident_id).first()
        if incident and incident.status == "AWAITING_APPROVAL":
            incident.status = "DIAGNOSED"
            for ticket in db.query(Ticket).filter(
                Ticket.incident_id == incident.id, Ticket.status == "AWAITING_APPROVAL"
            ):
                ticket.status = "OPEN"

        db.add(
            AuditLog(
                incident_id=approval.incident_id,
                action="APPROVAL_REJECTED",
                actor=actor,
                details=f"Approval #{approval.id} rejected for '{approval.requested_action}'"
                + (f" ({comment})" if comment else ""),
            )
        )
        db.commit()
        db.refresh(approval)

        await manager.broadcast(
            "approval_rejected",
            {
                "approval_id": approval.id,
                "incident_id": approval.incident_id,
                "rejected_by": actor,
            },
        )
        return approval


approval_service = ApprovalService()
