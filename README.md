# Mini Task/Ticket Tracker

A small full-stack ticket tracker: a **FastAPI** backend that stores tickets in **SQLite**,
**Pydantic** request validation, a **Streamlit** UI, and a **pytest** suite.
Built for NED AI Bootcamp, Week 1 Day 2 (Class 5 project).

## Features

| | Feature |
|---|---|
| Required | `GET /health`, create tickets (`POST /tickets` → 201), list tickets (`GET /tickets`) |
| Required | Update a ticket's `status` and/or `priority` (`PATCH /tickets/{id}`), 404 for an unknown ID |
| Required | 422 for an empty/blank title, an invalid `priority`, or an invalid `status` |
| Required | Streamlit UI: create tickets, view them, and change status (`open` → `in_progress` → `done`) |
| Stretch | Filter `GET /tickets?status=...&priority=...`, with filter dropdowns in the UI |
| Stretch | `created_at` shown in local time (e.g. `16 Dec 2026, 06:45 PM`) instead of a raw ISO string |
| Stretch | `DELETE /tickets/{id}` (204, or 404 if missing) with a confirm-before-delete button in the UI |

Tickets are saved in `tickets.db`, so they are still there after you restart the server.

## Project structure

```
app/
  __init__.py        makes app/ a package (so `uvicorn app.main:app` works)
  schemas.py         Pydantic models: TicketCreate, TicketUpdate, TicketOut + validation rules
  db.py              all SQL lives here (parameterized queries only)
  main.py            FastAPI routes; create_app(db_path) lets tests use a temp database
ui/
  streamlit_app.py   Streamlit front end; talks to the API over HTTP, never to SQLite
tests/
  test_tickets.py    pytest suite (each test gets its own tmp_path database)
.env.example         DB_PATH and API_URL defaults; copy to .env
requirements.txt
```

## Setup

Requires **Python 3.11+** (developed and tested on Python 3.13) and Git.

```bash
git clone <your-repo-url> ticket-tracker
cd ticket-tracker

python -m venv .venv
```

Activate the virtual environment (do this in **every** terminal you open for this project):

| Shell | Command |
|---|---|
| Windows PowerShell | `.venv\Scripts\Activate.ps1` |
| Windows Git Bash | `source .venv/Scripts/activate` |
| macOS / Linux | `source .venv/bin/activate` |

> PowerShell says "running scripts is disabled"? Run
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then activate again.

Install dependencies and create your `.env`:

```bash
pip install -r requirements.txt
cp .env.example .env            # PowerShell: Copy-Item .env.example .env
```

`.env` holds two settings:

| Variable | Default | Used by |
|---|---|---|
| `DB_PATH` | `tickets.db` | the API: which SQLite file to use (created automatically) |
| `API_URL` | `http://127.0.0.1:8000` | the Streamlit UI: where the API is running |

`.env`, `.venv/` and `*.db` are in `.gitignore` and must never be committed.

## Run the app (two terminals, `.venv` activated in both)

**Terminal 1: API**

```bash
uvicorn app.main:app --reload
```

- Swagger docs (try every endpoint in the browser): <http://127.0.0.1:8000/docs>
- Health check: <http://127.0.0.1:8000/health> → `{"status": "ok"}`

**Terminal 2: UI**

```bash
streamlit run ui/streamlit_app.py
```

- Opens <http://localhost:8501>. Start the API first, or the UI shows "Could not reach the API".

Run both commands from the project root (the folder with `app/` and `ui/`), so `tickets.db`
and `.env` are found.

To look inside the database: `sqlite3 -header -column tickets.db "SELECT * FROM tickets;"`,
or open `tickets.db` with the **SQLite Viewer** extension (`qwtel.sqlite-viewer`) in VS Code.

## Run the tests

```bash
pytest -v
```

Expected result: **17 passed**. Each test builds the app with `create_app(db_path=tmp_path / ...)`,
so tests run against a throwaway database and never touch your `tickets.db`.

You may also see **1 warning**, `StarletteDeprecationWarning: Using httpx with starlette.testclient
is deprecated`. It comes from the installed Starlette version's test client, not from this
project, and does not affect the results.

What the suite covers:

| Area | Tests |
|---|---|
| Health, create, list | `test_health`, `test_create_and_list_ticket` |
| Update (PATCH) | `test_update_ticket_status`, `test_partial_update_keeps_other_fields_and_persists` |
| Validation (422) | invalid priority; empty, whitespace-only, missing and too-long titles; invalid status/priority and empty body on PATCH |
| Not found (404) | `test_update_missing_ticket_returns_404`, `test_delete_missing_ticket_returns_404` |
| Stretch | filtering by status/priority, invalid filter → 422, `test_delete_ticket` |

## API reference

| Method | Path | Body / query | Success | Errors |
|---|---|---|---|---|
| GET | `/health` | | 200 `{"status": "ok"}` | |
| GET | `/tickets` | optional `?status=open\|in_progress\|done`, `?priority=low\|medium\|high` | 200 list, newest first | 422 bad filter value |
| POST | `/tickets` | `{"title": "...", "description": "...", "priority": "medium"}` | 201 created ticket | 422 |
| PATCH | `/tickets/{id}` | `{"status": "done"}` and/or `{"priority": "high"}` | 200 updated ticket | 404, 422 |
| DELETE | `/tickets/{id}` | | 204 (empty body) | 404 |

Validation rules (`app/schemas.py`):

- `title`: required, 1-120 characters after trimming spaces (so `"   "` is rejected).
- `description`: optional, up to 500 characters.
- `priority`: `low`, `medium` (default) or `high`. `status`: `open` (new tickets), `in_progress` or `done`.
- `PATCH` must include at least one of `status` / `priority`, so `{}` is a 422, not a silent no-op.

Example with curl:

```bash
curl -X POST http://127.0.0.1:8000/tickets -H "Content-Type: application/json" \
     -d '{"title": "Write README", "priority": "high"}'
curl -X PATCH http://127.0.0.1:8000/tickets/1 -H "Content-Type: application/json" \
     -d '{"status": "in_progress"}'
curl "http://127.0.0.1:8000/tickets?status=in_progress"
```

## Design decisions and a bug I fixed

**Bug: SQLite connections were never closed.** The starter code used
`with sqlite3.connect(path) as conn:`. That reads as if it closes the connection, but Python's
built-in sqlite3 context manager only **commits or rolls back**; it never closes. Every query
left its connection for the garbage collector to clean up, which Python 3.13 reports as
`ResourceWarning: unclosed database` (visible with `pytest -W error::ResourceWarning`).
Until then the file handle stays open, and on Windows an open handle stops `tickets.db` from
being deleted or moved. `_connect()` in `app/db.py` is now a `@contextmanager` that commits on
success, rolls back on an exception, and always closes the connection in `finally`.
`pytest -W error::ResourceWarning` now passes.

**One atomic UPDATE for PATCH.** `update_ticket()` runs a single query:

```sql
UPDATE tickets
SET status = COALESCE(?, status), priority = COALESCE(?, priority)
WHERE id = ?
```

`COALESCE(new, current)` keeps the current value when a field was not sent (`None` → SQL `NULL`),
so a priority-only PATCH never resets the status. `cursor.rowcount == 0` means no row has that ID,
which the route turns into a 404. This replaces a "read the ticket, then write it" approach that
needs two queries and could act on stale data.

**Validation lives in the schemas, not the routes.** The starter rejected whitespace-only titles
with a manual `if` inside the route, which returned a different error shape from every other 422.
`TicketCreate` now uses `str_strip_whitespace=True` with `min_length=1`, so Pydantic rejects
`"   "` like any other invalid field, and the route has no validation code.

**Parameterized SQL everywhere.** Values are always bound with `?` / `:name` placeholders, never
put into the SQL string. Even the optional filters use fixed SQL:
`WHERE (:status IS NULL OR status = :status)`, where passing `None` switches a filter off.

**The UI only talks to the API.** Streamlit uses `httpx` to call FastAPI and never opens the
database, so validation and business rules live in one place. After an update or delete the UI
calls `st.rerun()` so it re-fetches and shows what is actually saved in SQLite.
