"""Human-in-the-loop approval endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth import AuthContext, require_admin, require_operator
from app.database import get_db
from app.schemas.common import ok
from app.schemas.execution import ApprovalActionRequest, ApprovalResponse
from app.services.approval_service import approval_service

router = APIRouter(prefix="/api/approvals", tags=["Approvals"])


@router.get("", dependencies=[Depends(require_operator)])
def list_approvals(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
):
    approvals = approval_service.list_approvals(db, status_filter=status_filter)
    data = [ApprovalResponse.model_validate(a).model_dump(mode="json") for a in approvals]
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
        data=ApprovalResponse.model_validate(approval).model_dump(mode="json"),
        message="Approval granted and execution triggered",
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
        data=ApprovalResponse.model_validate(approval).model_dump(mode="json"),
        message="Approval rejected",
    )
