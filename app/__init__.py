"""Why does `app/__init__.py` exist?

In Python, adding `__init__.py` inside a folder turns that folder into a **package**.
That is what makes imports like `from app import db`, `from app.schemas import TicketCreate`,
and `uvicorn app.main:app --reload` work cleanly.
"""
