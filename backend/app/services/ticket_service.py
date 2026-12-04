"""Ticket management service."""

from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.incident import Incident
from app.models.ticket import Ticket
from app.schemas.ticket import TicketCreate, TicketUpdate


class TicketService:
    """Handles ticket CRUD and automatic ticket creation for incidents."""

    def list_tickets(
        self,
        db: Session,
        status_filter: Optional[str] = None,
        incident_id: Optional[int] = None,
    ) -> List[Ticket]:
        query = db.query(Ticket)
        if status_filter:
            query = query.filter(Ticket.status == status_filter.upper())
        if incident_id is not None:
            query = query.filter(Ticket.incident_id == incident_id)
        return query.order_by(Ticket.created_at.desc()).all()

    def get_ticket(self, db: Session, ticket_id: int) -> Ticket:
        ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
        if not ticket:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Ticket {ticket_id} not found",
            )
        return ticket

    def create_ticket(self, db: Session, payload: TicketCreate, actor: str = "operator") -> Ticket:
        incident = db.query(Incident).filter(Incident.id == payload.incident_id).first()
        if not incident:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Incident {payload.incident_id} not found",
            )

        if payload.status in ("RESOLVED", "CLOSED") and incident.status != "RESOLVED":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot resolve or close ticket before linked incident recovery is verified.",
            )

        ticket = Ticket(
            incident_id=payload.incident_id,
            title=payload.title,
            description=payload.description,
            priority=payload.priority,
            status=payload.status,
            assigned_to=payload.assigned_to,
        )
        db.add(ticket)
        db.flush()

        db.add(
            AuditLog(
                incident_id=payload.incident_id,
                action="TICKET_CREATED",
                actor=actor,
                details=f"Ticket #{ticket.id} created with priority {ticket.priority}",
            )
        )
        db.commit()
        db.refresh(ticket)
        return ticket

    def create_auto_ticket_for_incident(self, db: Session, incident: Incident) -> Ticket:
        """Automatically create a ticket when a new incident is registered."""
        ticket = Ticket(
            incident_id=incident.id,
            title=f"[INC-{incident.id}] {incident.title}",
            description=incident.description,
            priority=incident.severity,
            status="OPEN",
            assigned_to="Autonomous Triage Agent",
        )
        db.add(ticket)
        db.flush()
        db.add(
            AuditLog(
                incident_id=incident.id,
                action="AUTO_TICKET_CREATED",
                actor="system",
                details=f"Auto-created Ticket #{ticket.id} for Incident #{incident.id}",
            )
        )
        return ticket

    def update_ticket(
        self, db: Session, ticket_id: int, payload: TicketUpdate, actor: str = "operator"
    ) -> Ticket:
        ticket = self.get_ticket(db, ticket_id)
        update_data = payload.model_dump(exclude_unset=True)

        if update_data.get("status") in ("RESOLVED", "CLOSED") and ticket.status not in (
            "RESOLVED",
            "CLOSED",
        ):
            incident = db.query(Incident).filter(Incident.id == ticket.incident_id).first()
            if not incident or incident.status != "RESOLVED":
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Cannot resolve or close ticket before linked incident recovery is verified.",
                )

        for field, value in update_data.items():
            setattr(ticket, field, value)

        db.add(
            AuditLog(
                incident_id=ticket.incident_id,
                action="TICKET_UPDATED",
                actor=actor,
                details=f"Ticket #{ticket.id} updated: {list(update_data.keys())}",
            )
        )
        db.commit()
        db.refresh(ticket)
        return ticket


ticket_service = TicketService()
