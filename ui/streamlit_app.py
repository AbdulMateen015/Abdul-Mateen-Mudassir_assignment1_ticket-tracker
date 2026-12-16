"""Streamlit UI for the Mini Ticket Tracker.

The UI never touches SQLite directly: every read and write goes through the FastAPI
backend over HTTP, so the API (and its Pydantic validation) stays the single source of truth.
"""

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


def fetch_tickets() -> list[dict[str, Any]]:
    """GET /tickets, or show a warning and return an empty list if the API is unreachable."""
    try:
        resp = httpx.get(f"{API_URL}/tickets", timeout=TIMEOUT_SECONDS)
        resp.raise_for_status()
    except httpx.HTTPError as exc:
        st.warning(f"Could not load tickets from {API_URL}: {exc}")
        return []
    return resp.json()


def update_ticket_status(ticket_id: int, new_status: str) -> None:
    """PATCH a ticket's status, then rerun so the list shows the value saved in SQLite."""
    try:
        resp = httpx.patch(
            f"{API_URL}/tickets/{ticket_id}",
            json={"status": new_status},
            timeout=TIMEOUT_SECONDS,
        )
    except httpx.HTTPError as exc:
        st.error(f"API request failed: {exc}")
        return
    if resp.status_code != 200:
        st.error(f"Could not update ticket #{ticket_id} ({resp.status_code}): {resp.text}")
        return
    # `st.rerun()` restarts the script, so stash the message to show on the next run.
    st.session_state["flash"] = f"Ticket #{ticket_id} moved to {STATUS_LABELS[new_status]}."
    st.rerun()


def render_ticket(ticket: dict[str, Any]) -> None:
    """Show one ticket with a status selector and an Update button."""
    ticket_id = ticket["id"]
    with st.container(border=True):
        info_col, action_col = st.columns([3, 2], vertical_alignment="center")
        with info_col:
            st.markdown(f"**#{ticket_id} {ticket['title']}**")
            st.caption(
                f"priority: `{ticket['priority']}` | status: `{STATUS_LABELS[ticket['status']]}`"
            )
            if ticket["description"]:
                st.caption(ticket["description"])
        with action_col:
            new_status = st.selectbox(
                "Status",
                options=STATUSES,
                index=STATUSES.index(ticket["status"]),
                format_func=STATUS_LABELS.get,
                key=f"status_{ticket_id}",
            )
            if st.button(
                "Update status",
                key=f"update_{ticket_id}",
                disabled=new_status == ticket["status"],
                width="stretch",
            ):
                update_ticket_status(ticket_id, new_status)


st.set_page_config(page_title="Mini Ticket Tracker", layout="centered")
st.title("Mini Ticket Tracker")

if flash := st.session_state.pop("flash", None):
    st.success(flash)

# 1. Form to create a new ticket via POST /tickets
with st.form("create_ticket"):
    st.subheader("New Ticket")
    title = st.text_input("Title", placeholder="Add PATCH endpoint for ticket status")
    description = st.text_area("Description", placeholder="Optional context")
    priority = st.selectbox("Priority", options=PRIORITIES, index=1)
    submitted = st.form_submit_button("Create Ticket")

    if submitted:
        try:
            resp = httpx.post(
                f"{API_URL}/tickets",
                json={"title": title, "description": description, "priority": priority},
                timeout=TIMEOUT_SECONDS,
            )
            if resp.status_code == 201:
                st.success("Ticket created.")
            else:
                st.error(f"Error ({resp.status_code}): {resp.text}")
        except httpx.HTTPError as exc:
            st.error(f"API request failed: {exc}")

# 2. Fetch and display all tickets via GET /tickets, each with a status control (PATCH)
st.subheader("All Tickets")
tickets = fetch_tickets()

if not tickets:
    st.info("No tickets yet.")
else:
    for ticket in tickets:
        render_ticket(ticket)
