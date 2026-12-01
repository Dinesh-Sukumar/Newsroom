# Validation report — 2026-11-26

Run from the repository root on Windows with Python 3.11 and a local loopback PostgreSQL 18 instance.

| Command | Result |
|---|---|
| `python -m alembic -c backend/alembic.ini upgrade head` | Passed |
| `python -m alembic -c backend/alembic.ini current` | `46fe940b4953 (head)` |
| `python -m alembic -c backend/alembic.ini check` | No new upgrade operations detected |
| `python -m pytest backend/tests -q` | 37 passed; one upstream Starlette TestClient deprecation warning |
| `python -m ruff check backend/app backend/tests scripts/test_dashboard.py scripts/local_postgres.py` | Passed |
| `python -m bandit -r backend/app -q` | Passed, no findings |
| `python -m pip check` | No broken requirements |
| `npm run build` in `admin-dashboard` | Passed |
| `python scripts/test_dashboard.py` | Two Playwright tests passed against disposable PostgreSQL data |

`pip-audit --local` was attempted but could not contact its advisory endpoint because the configured local proxy rejected the connection. It is not recorded as passed.

The browser harness creates an isolated `e2e_*` schema, fills it with explicitly named test records, runs loopback backend and frontend processes, and drops the schema on completion. It does not alter the real newsroom tables or collect external sources.
