"""Approval workflow service for high-risk runbook executions."""

from datetime import datetime, timezone
from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.execution import Approval, Execution
from app.models.incident import Incident
from app.services.execution_service import execution_service
from app.websocket.manager import manager


class ApprovalService:
    """Manages human-in-the-loop approvals for risky operations."""

    def list_approvals(
        self, db: Session, status_filter: Optional[str] = None
    ) -> List[Approval]:
        query = db.query(Approval)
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

    async def approve(
        self, db: Session, approval_id: int, actor: str, comment: Optional[str] = None
    ) -> Approval:
        approval = self.get_approval(db, approval_id)
        if approval.approval_status != "PENDING":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Approval {approval_id} is already {approval.approval_status}",
            )

        approval.approval_status = "APPROVED"
        approval.approved_by = actor
        approval.approved_at = datetime.now(timezone.utc)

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

        # Trigger the associated execution if linked
        if approval.execution_id:
            execution = db.query(Execution).filter(Execution.id == approval.execution_id).first()
            if execution and execution.execution_status == "AWAITING_APPROVAL":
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

        approval.approval_status = "REJECTED"
        approval.approved_by = actor
        approval.approved_at = datetime.now(timezone.utc)

        if approval.execution_id:
            execution = db.query(Execution).filter(Execution.id == approval.execution_id).first()
            if execution and execution.execution_status in ("PENDING", "AWAITING_APPROVAL"):
                execution.execution_status = "REJECTED"
                execution.completed_at = datetime.now(timezone.utc)
                execution.output = f"Rejected by {actor}" + (f": {comment}" if comment else "")

        incident = db.query(Incident).filter(Incident.id == approval.incident_id).first()
        if incident and incident.status == "AWAITING_APPROVAL":
            incident.status = "DIAGNOSED"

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
