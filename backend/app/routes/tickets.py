"""Ticket management REST endpoints."""

from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.auth import AuthContext, require_operator
from app.database import get_db
from app.schemas.common import ok
from app.schemas.ticket import TicketCreate, TicketResponse, TicketUpdate
from app.services.ticket_service import ticket_service

router = APIRouter(prefix="/api/tickets", tags=["Tickets"])


@router.get("", dependencies=[Depends(require_operator)])
def list_tickets(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    incident_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
):
    tickets = ticket_service.list_tickets(
        db, status_filter=status_filter, incident_id=incident_id
    )
    data = [TicketResponse.model_validate(t).model_dump(mode="json") for t in tickets]
    return ok(data=data, message="Tickets retrieved successfully")


@router.get("/{ticket_id}", dependencies=[Depends(require_operator)])
def get_ticket(ticket_id: int, db: Session = Depends(get_db)):
    ticket = ticket_service.get_ticket(db, ticket_id)
    return ok(
        data=TicketResponse.model_validate(ticket).model_dump(mode="json"),
        message="Ticket retrieved successfully",
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_ticket(
    payload: TicketCreate,
    auth: AuthContext = Depends(require_operator),
    db: Session = Depends(get_db),
):
    ticket = ticket_service.create_ticket(db, payload, actor=auth.actor)
    return ok(
        data=TicketResponse.model_validate(ticket).model_dump(mode="json"),
        message="Ticket created successfully",
    )


@router.patch("/{ticket_id}")
def update_ticket(
    ticket_id: int,
    payload: TicketUpdate,
    auth: AuthContext = Depends(require_operator),
    db: Session = Depends(get_db),
):
    ticket = ticket_service.update_ticket(db, ticket_id, payload, actor=auth.actor)
    return ok(
        data=TicketResponse.model_validate(ticket).model_dump(mode="json"),
        message="Ticket updated successfully",
    )
