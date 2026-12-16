"""SQLite persistence layer for the Mini Ticket Tracker.

All SQL queries live in this file so `app/main.py` (FastAPI) and `ui/streamlit_app.py`
(Streamlit) stay clean and never write raw SQL directly. Every value is passed as a
bound parameter (`?` or `:name`), never formatted into the SQL string.
"""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


@contextmanager
def _connect(db_path: Path) -> Iterator[sqlite3.Connection]:
    """Open a SQLite connection, commit on success, roll back on error, and always close it.

    Why not plain `with sqlite3.connect(...) as conn:`? Python's built-in context manager
    only commits or rolls back the transaction. It never closes the connection, so each one
    was left for the garbage collector (Python 3.13 reports `ResourceWarning: unclosed
    database`). Closing here releases the file handle at a known point, which matters on
    Windows, where an open handle stops `tickets.db` from being deleted or moved.
    """
    conn = sqlite3.connect(db_path)
    # `sqlite3.Row` lets us read columns by name (`row["title"]`) and convert rows with `dict(row)`.
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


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
    with _connect(db_path) as conn:
        # `:status IS NULL OR status = :status` turns a filter off when its value is None,
        # so the SQL text never changes and every value is still a bound parameter.
        # `.fetchall()` reads all matching rows from the cursor into a list.
        rows = conn.execute(
            """
            SELECT * FROM tickets
            WHERE (:status IS NULL OR status = :status)
              AND (:priority IS NULL OR priority = :priority)
            ORDER BY id DESC
            """,
            {"status": status, "priority": priority},
        ).fetchall()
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
    """Update status and/or priority for a ticket and return the updated row.

    A `None` argument means "leave this column unchanged". Returns `None` when no
    ticket has the given ID, so the API layer can turn that into HTTP 404.
    """
    with _connect(db_path) as conn:
        # `COALESCE(?, status)` returns the first non-NULL value: the new value if one was
        # sent, otherwise the column's current value. One atomic UPDATE, no read-then-write.
        cursor = conn.execute(
            """
            UPDATE tickets
            SET status = COALESCE(?, status),
                priority = COALESCE(?, priority)
            WHERE id = ?
            """,
            (status, priority, ticket_id),
        )
        # `rowcount` is how many rows the UPDATE matched: 0 means the ID does not exist.
        if cursor.rowcount == 0:
            return None
        row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    return dict(row)


def delete_ticket(db_path: Path, ticket_id: int) -> bool:
    """Delete a ticket by ID. Returns False when no ticket had that ID."""
    with _connect(db_path) as conn:
        cursor = conn.execute("DELETE FROM tickets WHERE id = ?", (ticket_id,))
        deleted = cursor.rowcount > 0
    return deleted
