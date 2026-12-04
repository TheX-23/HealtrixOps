"""Runbook catalog and controlled execution forwarding endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth import AuthContext, require_operator
from app.database import get_db
from app.schemas.common import ok
from app.schemas.execution import ExecutionResponse, RunbookExecuteRequest
from app.services.execution_service import execution_service
from app.services.runbook_integration_service import runbook_integration_service

router = APIRouter(prefix="/api/runbooks", tags=["Runbooks"])


@router.get("", dependencies=[Depends(require_operator)])
def list_runbooks():
    runbooks = [rb.model_dump() for rb in runbook_integration_service.list_runbooks()]
    return ok(data=runbooks, message="Runbooks retrieved successfully")


@router.get("/{runbook_id}", dependencies=[Depends(require_operator)])
def get_runbook(runbook_id: str):
    runbook = runbook_integration_service.get_runbook(runbook_id)
    if not runbook:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Runbook '{runbook_id}' not found",
        )
    return ok(data=runbook.model_dump(), message="Runbook retrieved successfully")


@router.post("/execute", status_code=status.HTTP_202_ACCEPTED)
async def execute_runbook(
    payload: RunbookExecuteRequest,
    auth: AuthContext = Depends(require_operator),
    db: Session = Depends(get_db),
):
    """
    Forward a predefined runbook execution request to the execution integration module.
    High-risk or approval-gated runbooks are held in AWAITING_APPROVAL until approved.
    """
    execution = await execution_service.request_execution(
        db=db,
        incident_id=payload.incident_id,
        runbook_id=payload.runbook_id,
        requested_by=auth.actor,
        parameters=payload.parameters,
        target_id=payload.target_id,
    )
    msg = (
        "Execution queued pending administrator approval"
        if execution.execution_status == "AWAITING_APPROVAL"
        else f"Runbook execution finished with status {execution.execution_status}"
    )
    return ok(
        data=ExecutionResponse.model_validate(execution).model_dump(mode="json"),
        message=msg,
    )
