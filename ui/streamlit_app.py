"""Streamlit UI for the Mini Ticket Tracker.

The UI never touches SQLite directly: every read and write goes through the FastAPI
backend over HTTP, so the API (and its Pydantic validation) stays the single source of truth.
"""

from datetime import datetime
import os
from typing import Any

from dotenv import load_dotenv
import httpx  # HTTP client library used to call FastAPI endpoints
import streamlit as st

# Load `.env` variables (like API_URL) before calling `os.getenv(...)`.
load_dotenv()

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")
TIMEOUT_SECONDS = 5.0
PRIORITIES = ["low", "medium", "high"]
STATUSES = ["open", "in_progress", "done"]
STATUS_LABELS = {"open": "Open", "in_progress": "In progress", "done": "Done"}
ALL = "All"  # filter option meaning "do not filter on this field"


def status_label(value: str) -> str:
    """Nice label for a status ("in_progress" -> "In progress"); other values stay as they are."""
    return STATUS_LABELS.get(value, value)


def call_api(
    method: str, path: str, json: dict | None = None, params: dict | None = None
) -> httpx.Response | None:
    """Send one request to the FastAPI backend.

    Returns the response (whatever its status code), or shows an error and returns
    None when the API cannot be reached at all (server not running, timeout, ...).
    """
    try:
        return httpx.request(
            method, f"{API_URL}{path}", json=json, params=params, timeout=TIMEOUT_SECONDS
        )
    except httpx.HTTPError as exc:
        st.error(f"Could not reach the API at {API_URL}: {exc}")
        return None


def finish_with_message(message: str) -> None:
    """Rerun the script to reload tickets, showing `message` at the top of the next run."""
    # `st.rerun()` restarts the script from the top, so the message has to survive in
    # session state; it is popped (shown once) right under the page title.
    st.session_state["flash"] = message
    st.rerun()


def format_timestamp(iso_value: str) -> str:
    """Turn the stored UTC ISO timestamp into local time, e.g. '16 Dec 2026, 06:45 PM'."""
    try:
        return datetime.fromisoformat(iso_value).astimezone().strftime("%d %b %Y, %I:%M %p")
    except ValueError:
        return iso_value  # show the raw value rather than crash on unexpected data


def fetch_tickets(status: str | None, priority: str | None) -> list[dict[str, Any]]:
    """GET /tickets with optional filters; returns [] if the API is unreachable or errors."""
    params = {}
    if status is not None:
        params["status"] = status
    if priority is not None:
        params["priority"] = priority
    resp = call_api("GET", "/tickets", params=params)
    if resp is None:
        return []
    if resp.status_code != 200:
        st.error(f"Could not load tickets ({resp.status_code}): {resp.text}")
        return []
    return resp.json()


def create_ticket(title: str, description: str, priority: str) -> None:
    """POST /tickets and report the result (the API returns 422 for a blank title)."""
    resp = call_api(
        "POST",
        "/tickets",
        json={"title": title, "description": description, "priority": priority},
    )
    if resp is None:
        return
    if resp.status_code == 201:
        st.success(f"Ticket #{resp.json()['id']} created.")
    else:
        st.error(f"Error ({resp.status_code}): {resp.text}")


def update_ticket_status(ticket_id: int, new_status: str) -> None:
    """PATCH a ticket's status, then rerun so the list shows the value saved in SQLite."""
    resp = call_api("PATCH", f"/tickets/{ticket_id}", json={"status": new_status})
    if resp is None:
        return
    if resp.status_code != 200:
        st.error(f"Could not update ticket #{ticket_id} ({resp.status_code}): {resp.text}")
        return
    finish_with_message(f"Ticket #{ticket_id} moved to {STATUS_LABELS[new_status]}.")


def delete_ticket(ticket_id: int) -> None:
    """DELETE a ticket, then rerun so it disappears from the list."""
    resp = call_api("DELETE", f"/tickets/{ticket_id}")
    if resp is None:
        return
    if resp.status_code != 204:
        st.error(f"Could not delete ticket #{ticket_id} ({resp.status_code}): {resp.text}")
        return
    finish_with_message(f"Ticket #{ticket_id} deleted.")


def render_ticket(ticket: dict[str, Any]) -> None:
    """Show one ticket card: details on the left, status update and delete on the right."""
    ticket_id = ticket["id"]
    with st.container(border=True):
        info_col, action_col = st.columns([3, 2], vertical_alignment="center")
        with info_col:
            st.markdown(f"**#{ticket_id} {ticket['title']}**")
            st.caption(
                f"priority: `{ticket['priority']}` | status: `{STATUS_LABELS[ticket['status']]}`"
                f" | created {format_timestamp(ticket['created_at'])}"
            )
            if ticket["description"]:
                st.caption(ticket["description"])
        with action_col:
            new_status = st.selectbox(
                "Status",
                options=STATUSES,
                index=STATUSES.index(ticket["status"]),
                format_func=status_label,
                key=f"status_{ticket_id}",
            )
            update_col, delete_col = st.columns(2)
            with update_col:
                if st.button(
                    "Update",
                    key=f"update_{ticket_id}",
                    type="primary",
                    disabled=new_status == ticket["status"],
                    width="stretch",
                ):
                    update_ticket_status(ticket_id, new_status)
            with delete_col:
                # A popover asks for confirmation, so one stray click cannot delete a ticket.
                with st.popover("Delete", width="stretch"):
                    st.write(f"Delete ticket #{ticket_id}?")
                    if st.button("Yes, delete", key=f"delete_{ticket_id}"):
                        delete_ticket(ticket_id)


st.set_page_config(page_title="Mini Ticket Tracker", layout="centered")
st.title("Mini Ticket Tracker")

# Show (once) the message saved by `finish_with_message` before the last rerun.
flash = st.session_state.pop("flash", None)
if flash:
    st.success(flash)

# 1. Form to create a new ticket via POST /tickets
with st.form("create_ticket"):
    st.subheader("New Ticket")
    title = st.text_input("Title", placeholder="Add PATCH endpoint for ticket status")
    description = st.text_area("Description", placeholder="Optional context")
    priority = st.selectbox("Priority", options=PRIORITIES, index=1)
    if st.form_submit_button("Create Ticket"):
        create_ticket(title, description, priority)

# 2. List tickets via GET /tickets (with optional filters), each with update/delete controls
st.subheader("Tickets")
status_col, priority_col = st.columns(2)
with status_col:
    status_filter = st.selectbox(
        "Filter by status",
        options=[ALL] + STATUSES,
        format_func=status_label,
        key="filter_status",
    )
with priority_col:
    priority_filter = st.selectbox(
        "Filter by priority", options=[ALL] + PRIORITIES, key="filter_priority"
    )

is_filtered = status_filter != ALL or priority_filter != ALL
tickets = fetch_tickets(
    status=None if status_filter == ALL else status_filter,
    priority=None if priority_filter == ALL else priority_filter,
)

if not tickets:
    st.info("No tickets match these filters." if is_filtered else "No tickets yet.")
else:
    st.caption(f"Showing {len(tickets)} ticket(s), newest first.")
    for ticket in tickets:
        render_ticket(ticket)
