"""Pydantic request and response schemas for the Mini Ticket Tracker."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Priority = Literal["low", "medium", "high"]
Status = Literal["open", "in_progress", "done"]


class TicketCreate(BaseModel):
    """Input payload for creating a ticket."""

    # Strip surrounding whitespace BEFORE `min_length` runs, so a title of "   "
    # is rejected with a normal 422 validation error instead of saved as blank.
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(..., min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    priority: Priority = "medium"


class TicketUpdate(BaseModel):
    """Input payload for updating a ticket's status and/or priority."""

    status: Status | None = None
    priority: Priority | None = None

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> Self:
        """Reject an empty PATCH body: `{}` would otherwise be a silent no-op."""
        if self.status is None and self.priority is None:
            raise ValueError("Provide at least one of 'status' or 'priority'.")
        return self


class TicketOut(BaseModel):
    """Serialized ticket returned by the API."""

    id: int
    title: str
    description: str
    priority: Priority
    status: Status
    created_at: str
