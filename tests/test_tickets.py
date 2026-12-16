"""pytest suite for the Mini Ticket Tracker API.

Uses pytest's built-in `tmp_path` fixture so every test runs against its own
brand-new temporary SQLite file and never touches your real `tickets.db`.

Covers: health, create + list, update (PATCH), validation failures (422),
missing tickets (404), and the stretch goals (filters and DELETE).
"""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Add the project root (the folder above `tests/`) to `sys.path` so
# `from app.main import create_app` works no matter where pytest is started from.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.main import create_app


def _make_client(tmp_path: Path) -> TestClient:
    """Create a TestClient backed by a fresh temporary SQLite file."""
    app = create_app(db_path=tmp_path / "test_tickets.db")
    return TestClient(app)


def test_health(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_create_and_list_ticket(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    create_resp = client.post(
        "/tickets",
        json={"title": "Finish Class 5 starter", "description": "Implement PATCH", "priority": "high"},
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["title"] == "Finish Class 5 starter"
    assert created["status"] == "open"

    list_resp = client.get("/tickets")
    assert list_resp.status_code == 200
    items = list_resp.json()
    assert len(items) == 1
    assert items[0]["id"] == created["id"]


def test_update_ticket_status(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    created = client.post("/tickets", json={"title": "Update me"}).json()

    resp = client.patch(f"/tickets/{created['id']}", json={"status": "done"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "done"


def test_partial_update_keeps_other_fields_and_persists(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    created = client.post("/tickets", json={"title": "Partial update", "priority": "low"}).json()

    client.patch(f"/tickets/{created['id']}", json={"status": "in_progress"})
    resp = client.patch(f"/tickets/{created['id']}", json={"priority": "high"})

    assert resp.status_code == 200
    body = resp.json()
    assert body["priority"] == "high"
    assert body["status"] == "in_progress"  # not reset by the priority-only PATCH
    assert body["title"] == "Partial update"
    # A brand-new client on the same file proves the change was written to SQLite.
    reloaded = _make_client(tmp_path).get("/tickets").json()
    assert reloaded[0]["status"] == "in_progress"
    assert reloaded[0]["priority"] == "high"


def test_create_ticket_invalid_priority(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    resp = client.post("/tickets", json={"title": "Bad priority", "priority": "critical"})
    assert resp.status_code == 422


# `parametrize` runs the same test once for each payload in the list.
@pytest.mark.parametrize(
    "payload",
    [
        {"title": ""},  # empty title
        {"title": "   "},  # only spaces
        {"description": "no title at all"},  # title missing
        {"title": "x" * 121},  # longer than 120 characters
    ],
    ids=["empty-title", "spaces-title", "missing-title", "too-long-title"],
)
def test_create_ticket_rejects_bad_title(tmp_path: Path, payload: dict) -> None:
    client = _make_client(tmp_path)
    resp = client.post("/tickets", json=payload)
    assert resp.status_code == 422
    assert client.get("/tickets").json() == []  # nothing was saved


@pytest.mark.parametrize(
    "payload",
    [
        {"status": "closed"},  # not a valid status
        {"priority": "urgent"},  # not a valid priority
        {},  # nothing to update
    ],
    ids=["invalid-status", "invalid-priority", "empty-body"],
)
def test_update_ticket_rejects_invalid_payload(tmp_path: Path, payload: dict) -> None:
    client = _make_client(tmp_path)
    created = client.post("/tickets", json={"title": "Validate my PATCH"}).json()

    resp = client.patch(f"/tickets/{created['id']}", json=payload)

    assert resp.status_code == 422
    unchanged = client.get("/tickets").json()[0]
    assert unchanged["status"] == "open"
    assert unchanged["priority"] == "medium"


def test_update_missing_ticket_returns_404(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    resp = client.patch("/tickets/9999", json={"status": "done"})
    assert resp.status_code == 404
    assert resp.json() == {"detail": "Ticket 9999 not found"}


# --- Stretch goals: filtering and DELETE ---------------------------------------------


def _titles(client: TestClient, filters: dict) -> list[str]:
    """Call GET /tickets with the given filters and return just the ticket titles."""
    resp = client.get("/tickets", params=filters)
    assert resp.status_code == 200
    return [ticket["title"] for ticket in resp.json()]


def test_list_tickets_filters_by_status_and_priority(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    client.post("/tickets", json={"title": "Low open", "priority": "low"})
    client.post("/tickets", json={"title": "High open", "priority": "high"})
    done = client.post("/tickets", json={"title": "High done", "priority": "high"}).json()
    client.patch(f"/tickets/{done['id']}", json={"status": "done"})

    # Results come back newest first.
    assert _titles(client, {"priority": "high"}) == ["High done", "High open"]
    assert _titles(client, {"status": "open"}) == ["High open", "Low open"]
    assert _titles(client, {"status": "open", "priority": "high"}) == ["High open"]
    assert _titles(client, {"status": "in_progress"}) == []
    assert len(_titles(client, {})) == 3  # no filters = all tickets


def test_list_tickets_rejects_invalid_filter(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    assert client.get("/tickets", params={"status": "closed"}).status_code == 422
    assert client.get("/tickets", params={"priority": "urgent"}).status_code == 422


def test_delete_ticket(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    client.post("/tickets", json={"title": "Keep me"})
    remove = client.post("/tickets", json={"title": "Delete me"}).json()

    resp = client.delete(f"/tickets/{remove['id']}")

    assert resp.status_code == 204
    assert resp.content == b""  # 204 means "success, no body"
    assert _titles(client, {}) == ["Keep me"]
    # Deleting the same ticket twice: it is gone, so the second call is a 404.
    assert client.delete(f"/tickets/{remove['id']}").status_code == 404


def test_delete_missing_ticket_returns_404(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    resp = client.delete("/tickets/9999")
    assert resp.status_code == 404
    assert resp.json() == {"detail": "Ticket 9999 not found"}
