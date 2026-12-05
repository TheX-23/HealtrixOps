"""Execution tracking and result update endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.auth import AuthContext, require_executor, require_operator
from app.database import get_db
from app.schemas.common import ok
from app.schemas.execution import ExecutionCreate, ExecutionResponse, ExecutionUpdate
from app.services.execution_service import execution_service

router = APIRouter(prefix="/api/executions", tags=["Executions"])


@router.get("", dependencies=[Depends(require_operator)])
def list_executions(
    incident_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
):
    executions = execution_service.list_executions(
        db, incident_id=incident_id, status_filter=status_filter
    )
    data = [ExecutionResponse.model_validate(e).model_dump(mode="json") for e in executions]
    return ok(data=data, message="Executions retrieved successfully")


@router.get("/{execution_id}", dependencies=[Depends(require_operator)])
def get_execution(execution_id: int, db: Session = Depends(get_db)):
    execution = execution_service.get_execution(db, execution_id)
    return ok(
        data=ExecutionResponse.model_validate(execution).model_dump(mode="json"),
        message="Execution retrieved successfully",
    )


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_execution(
    payload: ExecutionCreate,
    auth: AuthContext = Depends(require_operator),
    db: Session = Depends(get_db),
):
    execution = await execution_service.create_execution_record(db, payload, actor=auth.actor)
    return ok(
        data=ExecutionResponse.model_validate(execution).model_dump(mode="json"),
        message="Execution request registered successfully",
    )


@router.patch("/{execution_id}")
async def update_execution(
    execution_id: int,
    payload: ExecutionUpdate,
    auth: AuthContext = Depends(require_executor),
    db: Session = Depends(get_db),
):
    execution = await execution_service.update_execution(
        db, execution_id, payload, actor=auth.actor
    )
    return ok(
        data=ExecutionResponse.model_validate(execution).model_dump(mode="json"),
        message="Execution updated successfully",
    )
