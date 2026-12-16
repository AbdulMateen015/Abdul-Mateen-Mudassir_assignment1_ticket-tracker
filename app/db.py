"""SQLite persistence layer for the Mini Ticket Tracker.

All SQL queries live in this file so `app/main.py` (FastAPI) and `ui/streamlit_app.py`
(Streamlit) stay clean and never write raw SQL directly. Values are always passed with
`?` placeholders, never pasted into the SQL string.
"""

import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


@contextmanager
def _connect(db_path: Path):
    """Open a connection to the SQLite `.db` file, and close it again when the `with` block ends.

    Note: `with sqlite3.connect(...) as conn:` on its own only COMMITS at the end of the
    block. It does NOT close the connection, so connections were left open
    (Python 3.13 warns: `ResourceWarning: unclosed database`). The `finally` below fixes that.
    """
    conn = sqlite3.connect(db_path)
    # `sqlite3.Row` lets us read columns by name (`row["title"]`) and convert rows with `dict(row)`.
    conn.row_factory = sqlite3.Row
    try:
        with conn:  # commits if the block succeeds, rolls back if it raises an error
            yield conn
    finally:
        conn.close()  # always runs, even after an error


def init_db(db_path: Path) -> None:
    """Create the `tickets` table if it does not exist."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with _connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                priority TEXT NOT NULL DEFAULT 'medium',
                status TEXT NOT NULL DEFAULT 'open',
                created_at TEXT NOT NULL
            )
            """
        )


def create_ticket(
    db_path: Path,
    title: str,
    description: str = "",
    priority: str = "medium",
) -> dict[str, Any]:
    """Insert a ticket using parameterized `?` SQL and return the created row."""
    created_at = datetime.now(UTC).isoformat()
    with _connect(db_path) as conn:
        # `cursor` is the handle returned by `conn.execute(...)` that tracks the SQL statement.
        cursor = conn.execute(
            """
            INSERT INTO tickets (title, description, priority, status, created_at)
            VALUES (?, ?, ?, 'open', ?)
            """,
            (title.strip(), description.strip(), priority, created_at),
        )
        # `cursor.lastrowid` holds the auto-incremented `id` SQLite just assigned.
        ticket_id = cursor.lastrowid
        # `(ticket_id,)` has a trailing comma to make a 1-item tuple.
        row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    return dict(row)


def list_tickets(
    db_path: Path,
    status: str | None = None,
    priority: str | None = None,
) -> list[dict[str, Any]]:
    """Return tickets ordered newest first, optionally filtered by status and/or priority."""
    query = "SELECT * FROM tickets"
    conditions = []
    values = []
    if status is not None:
        conditions.append("status = ?")
        values.append(status)
    if priority is not None:
        conditions.append("priority = ?")
        values.append(priority)
    # Only the fixed text "status = ?" / "priority = ?" is added to the SQL.
    # The actual values still go in separately through the `?` placeholders.
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY id DESC"

    with _connect(db_path) as conn:
        # `.fetchall()` reads all matching rows from the cursor into a list.
        rows = conn.execute(query, values).fetchall()
    return [dict(row) for row in rows]


def get_ticket(db_path: Path, ticket_id: int) -> dict[str, Any] | None:
    """Return a single ticket by ID, or None if not found."""
    with _connect(db_path) as conn:
        # `.fetchone()` returns one sqlite3.Row, or None if no row matched.
        row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    return dict(row) if row is not None else None


def update_ticket(
    db_path: Path,
    ticket_id: int,
    status: str | None = None,
    priority: str | None = None,
) -> dict[str, Any] | None:
    """Update status and/or priority for a ticket and return the updated ticket.

    Returns None if there is no ticket with this ID (the API turns that into a 404).
    """
    # 1. Make sure the ticket exists.
    existing = get_ticket(db_path, ticket_id)
    if existing is None:
        return None

    # 2. Keep the old value for anything that was not sent (None means "not sent").
    new_status = status if status is not None else existing["status"]
    new_priority = priority if priority is not None else existing["priority"]

    # 3. Save the new values with a parameterized UPDATE.
    with _connect(db_path) as conn:
        conn.execute(
            "UPDATE tickets SET status = ?, priority = ? WHERE id = ?",
            (new_status, new_priority, ticket_id),
        )

    # 4. Read the ticket back so we return exactly what is saved in the database.
    return get_ticket(db_path, ticket_id)


def delete_ticket(db_path: Path, ticket_id: int) -> bool:
    """Delete a ticket by ID. Returns False if there was no ticket with that ID."""
    with _connect(db_path) as conn:
        cursor = conn.execute("DELETE FROM tickets WHERE id = ?", (ticket_id,))
        # `rowcount` = how many rows the DELETE removed (0 means the ID did not exist).
        deleted = cursor.rowcount > 0
    return deleted
