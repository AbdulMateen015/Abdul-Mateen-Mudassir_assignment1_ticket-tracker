# Mini Task/Ticket Tracker (Class 5 Starter Repo)

Starter repository for Module 1 Class 5 (TA-led Integration Sprint).

## Setup (from inside `08_class5_starter_repo/`)

*(Tip: if you already activated `week1/day2/.venv`, you can reuse it via `source ../.venv/bin/activate` on macOS/Linux or `source ../.venv/Scripts/activate` on Windows Git Bash, or create a standalone `.venv` below.)*

### Option A: Standard Python `venv` + `pip`
```bash
python -m venv .venv
source .venv/bin/activate   # Windows Git Bash: source .venv/Scripts/activate | PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
Then create `.env` (in VS Code: create `.env` and copy the 2 lines from `.env.example`, or run `cp .env.example .env`).

### Option B: `uv`
```bash
uv venv
source .venv/bin/activate
uv pip install -r requirements.txt
```

## Run the App (Two Terminals, activate `.venv` in both!)
Start the FastAPI backend (Terminal 1):
```bash
uvicorn app.main:app --reload
```
*(Why `app.main:app`? Because `app/` has an `__init__.py` file, making it a Python package!)*  
Open Swagger API docs at `http://127.0.0.1:8000/docs`.

Start the Streamlit UI (Terminal 2 — remember to activate `.venv` first):
```bash
streamlit run ui/streamlit_app.py
```
- Browser UI: `http://localhost:8501`
- Inspect `tickets.db`: install **SQLite Viewer** (`qwtel.sqlite-viewer`) in VS Code, or run `sqlite3 -header -column tickets.db "SELECT * FROM tickets;"`.

## Run Tests
```bash
pytest -v
```
Baseline out of the box: **2 passed, 3 skipped**.

## Student TODO Checklist
1. Implement `update_ticket()` in `app/db.py` using parameterized SQL (`?` placeholders).
2. Implement `PATCH /tickets/{ticket_id}` in `app/main.py` (return HTTP `404` when the ticket ID does not exist).
3. Add status update controls in `ui/streamlit_app.py` so users can update a ticket from Streamlit.
4. Remove the `@pytest.mark.skip(...)` decorators in `tests/test_tickets.py` and make all 5 tests pass.
5. Keep `.env`, `.venv/`, and `*.db` out of Git, and update this `README.md` with any stretch features you added.
