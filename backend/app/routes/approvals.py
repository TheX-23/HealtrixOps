"""Human-in-the-loop approval endpoints."""

import json
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth import AuthContext, require_admin, require_operator
from app.database import get_db
from app.models.execution import Approval
from app.services.runbook_integration_service import runbook_integration_service
from app.schemas.common import ok
from app.schemas.execution import ApprovalActionRequest, ApprovalResponse
from app.services.approval_service import approval_service

router = APIRouter(prefix="/api/approvals", tags=["Approvals"])


def serialize_approval(approval: Approval):
    incident = approval.incident
    execution = approval.execution
    runbook = (
        runbook_integration_service.get_runbook(approval.runbook_id)
        if approval.runbook_id else None
    )
    evidence = incident.evidence_json if incident else None
    if incident and incident.analysis_json:
        try:
            analysis_evidence = json.loads(incident.analysis_json).get("evidence")
        except (AttributeError, ValueError):
            analysis_evidence = None
        if analysis_evidence:
            evidence = json.dumps(analysis_evidence, ensure_ascii=False, indent=2)
    response = ApprovalResponse.model_validate(approval)
    return response.model_copy(update={
        "runbook_name": execution.runbook_name if execution else (runbook.name if runbook else None),
        "incident_title": incident.title if incident else None,
        "affected_infrastructure": approval.target_id or (incident.monitored_target if incident else None),
        "diagnosis": incident.root_cause if incident else None,
        "evidence": evidence,
        "operational_impact": runbook.description if runbook and runbook.version == approval.runbook_version else None,
        "snapshot_recorded": bool(approval.approval_snapshot_hash and approval.runbook_version and not approval.is_seeded),
        "execution_status": execution.execution_status if execution else None,
        "verification_status": execution.verification_status if execution else None,
    }).model_dump(mode="json")


@router.get("", dependencies=[Depends(require_operator)])
def list_approvals(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
):
    approvals = approval_service.list_approvals(db, status_filter=status_filter)
    data = [serialize_approval(a) for a in approvals]
    return ok(data=data, message="Approvals retrieved successfully")


@router.post("/{approval_id}/approve")
async def approve_action(
    approval_id: int,
    payload: ApprovalActionRequest = ApprovalActionRequest(),
    auth: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    approval = await approval_service.approve(
        db, approval_id=approval_id, actor=auth.actor, comment=payload.comment
    )
    return ok(
        data=serialize_approval(approval),
        message="Approval decision recorded",
    )


@router.post("/{approval_id}/reject")
async def reject_action(
    approval_id: int,
    payload: ApprovalActionRequest = ApprovalActionRequest(),
    auth: AuthContext = Depends(require_admin),
    db: Session = Depends(get_db),
):
    approval = await approval_service.reject(
        db, approval_id=approval_id, actor=auth.actor, comment=payload.comment
    )
    return ok(
        data=serialize_approval(approval),
        message="Approval rejected",
    )
