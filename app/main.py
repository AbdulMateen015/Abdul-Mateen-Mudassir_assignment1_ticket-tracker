"""FastAPI entrypoint for the Mini Ticket Tracker."""

from contextlib import asynccontextmanager
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, status

from app import db
from app.schemas import Priority, Status, TicketCreate, TicketOut, TicketUpdate

# Load variables from `.env` (like DB_PATH) before calling `os.getenv(...)`.
load_dotenv()

DEFAULT_DB_PATH = Path(os.getenv("DB_PATH", "tickets.db"))


def _ticket_not_found(ticket_id: int) -> HTTPException:
    """Build the 404 error shared by every route that looks up a ticket by ID."""
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Ticket {ticket_id} not found",
    )


def create_app(db_path: Path | None = None) -> FastAPI:
    """Create a FastAPI app configured with the given SQLite database path (isolated for pytest)."""
    resolved_db = db_path or DEFAULT_DB_PATH
    if db_path is not None:
        db.init_db(resolved_db)

    # What is `@asynccontextmanager` + `lifespan`?
    # FastAPI runs code BEFORE `yield` once when the server starts up (creating the SQLite table),
    # and runs any code AFTER `yield` once when the server shuts down (Ctrl+C).
    # Mental model: like `beforeAll` / `afterAll` in JS tests or `IHostedService` in C#.
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        db.init_db(resolved_db)
        yield

    application = FastAPI(title="Mini Ticket Tracker API", version="0.1.0", lifespan=lifespan)
    # `application.state` stores app-wide config (like which SQLite file to use).
    application.state.db_path = resolved_db

    @application.get("/health")
    def health() -> dict[str, str]:
        """Liveness check used by the UI and by humans: `{"status": "ok"}`."""
        return {"status": "ok"}

    @application.get("/tickets", response_model=list[TicketOut])
    def get_tickets(
        # Named `status_filter` because `status` is already the FastAPI module imported above.
        # `alias="status"` keeps the URL simple: `/tickets?status=open`.
        status_filter: Status | None = Query(default=None, alias="status"),
        priority: Priority | None = None,
    ) -> list[dict]:
        """List tickets newest first, optionally filtered, e.g. `?status=open&priority=high`.

        An unknown filter value (like `?status=closed`) is rejected with 422.
        """
        return db.list_tickets(
            application.state.db_path, status=status_filter, priority=priority
        )

    @application.post("/tickets", response_model=TicketOut, status_code=status.HTTP_201_CREATED)
    def post_ticket(payload: TicketCreate) -> dict:
        """Create a ticket. Blank titles and bad priorities never reach this line:
        FastAPI validates `payload` against `TicketCreate` first and returns 422."""
        return db.create_ticket(
            application.state.db_path,
            title=payload.title,
            description=payload.description,
            priority=payload.priority,
        )

    @application.patch("/tickets/{ticket_id}", response_model=TicketOut)
    def patch_ticket(ticket_id: int, payload: TicketUpdate) -> dict:
        """Update a ticket's status and/or priority; 404 if the ticket does not exist."""
        updated = db.update_ticket(
            application.state.db_path,
            ticket_id,
            status=payload.status,
            priority=payload.priority,
        )
        if updated is None:
            raise _ticket_not_found(ticket_id)
        return updated

    @application.delete("/tickets/{ticket_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_ticket(ticket_id: int) -> None:
        """Delete a ticket; 204 with an empty body on success, 404 if it does not exist."""
        if not db.delete_ticket(application.state.db_path, ticket_id):
            raise _ticket_not_found(ticket_id)

    return application


# Default FastAPI instance loaded by `uvicorn app.main:app --reload`.
app = create_app()
