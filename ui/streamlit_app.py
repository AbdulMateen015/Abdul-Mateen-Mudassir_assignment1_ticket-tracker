"""Streamlit UI for the Mini Ticket Tracker starter repo."""

import os

from dotenv import load_dotenv
import httpx  # HTTP client library used to call FastAPI endpoints
import streamlit as st

# Load `.env` variables (like API_URL) before calling `os.getenv(...)`.
load_dotenv()

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")

st.set_page_config(page_title="Mini Ticket Tracker", layout="centered")
st.title("Mini Ticket Tracker")

# 1. Form to create a new ticket via POST /tickets
with st.form("create_ticket"):
    st.subheader("New Ticket")
    title = st.text_input("Title", placeholder="Add PATCH endpoint for ticket status")
    description = st.text_area("Description", placeholder="Optional context")
    priority = st.selectbox("Priority", options=["low", "medium", "high"], index=1)
    submitted = st.form_submit_button("Create Ticket")

    if submitted:
        try:
            resp = httpx.post(
                f"{API_URL}/tickets",
                json={"title": title, "description": description, "priority": priority},
                timeout=5.0,  # 5 seconds timeout
            )
            if resp.status_code == 201:
                st.success("Ticket created.")
            else:
                st.error(f"Error ({resp.status_code}): {resp.text}")
        except httpx.HTTPError as exc:
            st.error(f"API request failed: {exc}")

# 2. Fetch and display all tickets via GET /tickets
st.subheader("All Tickets")
try:
    list_resp = httpx.get(f"{API_URL}/tickets", timeout=5.0)  # 5 seconds timeout
    list_resp.raise_for_status()
    tickets = list_resp.json()
except httpx.HTTPError as exc:
    st.warning(f"Could not load tickets from {API_URL}: {exc}")
    tickets = []

if not tickets:
    st.info("No tickets yet.")
else:
    for ticket in tickets:
        st.markdown(
            f"**#{ticket['id']} {ticket['title']}** | priority: `{ticket['priority']}` | status: `{ticket['status']}`"
        )
        if ticket["description"]:
            st.caption(ticket["description"])

        # Student TODO:
        # Add a selectbox or button here that calls:
        # httpx.patch(f"{API_URL}/tickets/{ticket['id']}", json={"status": new_status}, timeout=5.0)
        # and then calls `st.rerun()` on HTTP 200 so the page reloads the updated status immediately.
