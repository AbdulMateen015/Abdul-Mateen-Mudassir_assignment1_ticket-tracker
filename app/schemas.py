"""Pydantic request and response schemas for the Mini Ticket Tracker."""

from typing import Literal

from pydantic import BaseModel, Field

Priority = Literal["low", "medium", "high"]
Status = Literal["open", "in_progress", "done"]


class TicketCreate(BaseModel):
    """Input payload for creating a ticket."""

    title: str = Field(..., min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    priority: Priority = "medium"


class TicketUpdate(BaseModel):
    """Input payload for updating a ticket's status or priority."""

    status: Status | None = None
    priority: Priority | None = None


class TicketOut(BaseModel):
    """Serialized ticket returned by the API."""

    id: int
    title: str
    description: str
    priority: Priority
    status: Status
    created_at: str
