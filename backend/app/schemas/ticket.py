"""Ticket Pydantic schemas."""

from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field

TicketPriorityType = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
TicketStatusType = Literal[
    "OPEN", "IN_PROGRESS", "AWAITING_APPROVAL", "RESOLVED", "CLOSED"
]


class TicketCreate(BaseModel):
    """Payload to create a ticket."""

    incident_id: int = Field(..., gt=0)
    title: str = Field(..., min_length=3, max_length=255)
    description: str = Field(..., min_length=3, max_length=5000)
    priority: TicketPriorityType = Field(default="MEDIUM")
    status: TicketStatusType = Field(default="OPEN")
    assigned_to: Optional[str] = Field(default="Autonomous Triage Agent", max_length=100)


class TicketUpdate(BaseModel):
    """Payload to update a ticket."""

    title: Optional[str] = Field(default=None, min_length=3, max_length=255)
    description: Optional[str] = Field(default=None, min_length=3, max_length=5000)
    priority: Optional[TicketPriorityType] = None
    status: Optional[TicketStatusType] = None
    assigned_to: Optional[str] = Field(default=None, max_length=100)


class TicketResponse(BaseModel):
    """Serialized ticket record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    incident_id: int
    title: str
    description: str
    priority: str
    status: str
    assigned_to: Optional[str] = None
    created_at: datetime
    updated_at: datetime
