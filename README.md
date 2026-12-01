# Bengaluru news engine

This workspace currently provides a local, PostgreSQL-backed Bengaluru Urban discovery desk. It stores permitted discovery metadata and links to original publishers. It does not republish publisher content or automatically publish news.

## Run locally on Windows

Open two PowerShell windows at the repository root.

```powershell
.\.venv\Scripts\Activate.ps1
python scripts\local_postgres.py
python -m alembic -c backend\alembic.ini upgrade head
python -m app.database.seed_discovery
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

```powershell
Set-Location admin-dashboard
npm install
npm run dev
```

Open `http://127.0.0.1:3000`. The PostgreSQL cluster only listens on `127.0.0.1:55432`; `.env` and `admin-dashboard/.env.local` are generated locally and excluded from source control.

If the dashboard says that credentials changed, stop both running development servers with `Ctrl+C`, run `python scripts\local_postgres.py` once to synchronize the local dashboard key, then start the backend and dashboard commands above again.

## Validate

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -q
Set-Location admin-dashboard; npm run build
Set-Location ..; .\.venv\Scripts\python.exe scripts\test_dashboard.py
```

The browser integration harness uses a separate schema and deletes it afterwards. It never writes test headlines to the actual newsroom database.

## Source status

Only GDELT metadata discovery is enabled. It is rate-limited by the provider at present, so the real dashboard can correctly show no reports until a permitted request succeeds. Google News is disabled because its robots policy blocks collection. PIB feeds remain disabled pending a documented permission decision. See `docs/PROJECT_STATE.md` and the Sources panel before enabling any provider.
