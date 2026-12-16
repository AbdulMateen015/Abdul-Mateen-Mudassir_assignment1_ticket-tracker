"""Pydantic request and response schemas for the Mini Ticket Tracker."""

from typing import Literal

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

    # Runs AFTER Pydantic has checked each field. An empty body `{}` would change
    # nothing, so we reject it with a 422 instead of silently doing nothing.
    @model_validator(mode="after")
    def check_something_to_update(self):
        if self.status is None and self.priority is None:
            raise ValueError("Send at least one of 'status' or 'priority'.")
        return self


class TicketOut(BaseModel):
    """Serialized ticket returned by the API."""

    id: int
    title: str
    description: str
    priority: Priority
    status: Status
    created_at: str
