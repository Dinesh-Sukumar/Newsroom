"""Browser integration against a disposable PostgreSQL schema, never live news data.

Requires an installed backend, a built dashboard and Playwright Chromium.
Both child servers bind loopback. No external collection runs in this harness.
"""

from __future__ import annotations

import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import time
from uuid import uuid4
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[1]
# The application settings use .env relative to the process directory. Make
# this harness independent of the directory from which it was invoked.
os.chdir(ROOT)

from app.core.config import settings  # noqa: E402
from app.database.models import Source, SourcePermission, RawNews  # noqa: E402


def wait_ready(url, processes, headers=None):
    for _ in range(120):
        if any(p.poll() is not None for p in processes):
            raise RuntimeError("Test server exited; inspect .runtime/e2e logs")
        try:
            if httpx.get(url, headers=headers, timeout=1).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.5)
    raise RuntimeError("Test server startup timed out; inspect .runtime/e2e logs")


def main():
    for port in (8001, 3001):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", port))
    node = shutil.which("node")
    if not node:
        raise SystemExit("Node.js is required")
    schema = "e2e_" + uuid4().hex
    root_engine = create_engine(settings.database_url)
    with root_engine.begin() as conn:
        conn.exec_driver_sql('CREATE SCHEMA "' + schema + '"')
    url = make_url(settings.database_url).update_query_dict(
        {"options": "-csearch_path=" + schema}
    )
    env = dict(
        os.environ,
        DATABASE_URL=url.render_as_string(hide_password=False),
        COLLECTION_ENABLED="false",
        ENVIRONMENT="development",
        NEWSROOM_API_KEY=secrets.token_urlsafe(40),
        BACKEND_URL="http://127.0.0.1:8001",
        CORS_ORIGINS="http://127.0.0.1:3001",
        E2E_BASE_URL="http://127.0.0.1:3001",
        DASHBOARD_ALLOWED_ORIGINS="http://127.0.0.1:3001",
        NEXT_TELEMETRY_DISABLED="1",
    )
    log_dir = ROOT / ".runtime" / "e2e"
    log_dir.mkdir(parents=True, exist_ok=True)
    processes, logs = [], []
    engine = create_engine(url)
    try:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "alembic",
                "-c",
                "backend/alembic.ini",
                "upgrade",
                "head",
            ],
            cwd=ROOT,
            env=env,
            check=True,
            timeout=60,
        )
        with Session(engine) as db, db.begin():
            source = Source(
                name="E2E TEST ONLY · approved source",
                source_type="rss",
                adapter="rss",
                rss_url="https://example.com/test-feed",
                active=True,
                next_scheduled_at=datetime.now(timezone.utc) + timedelta(days=1),
            )
            db.add(source)
            db.flush()
            db.add(SourcePermission(source_id=source.id, status="approved"))
            for i in range(27):
                db.add(
                    RawNews(
                        source_id=source.id,
                        external_id=str(i),
                        canonical_url=f"https://example.com/e2e/{i}",
                        original_url=f"https://example.com/e2e/{i}",
                        headline=f"E2E TEST ONLY: Whitefield water notice {i:02}",
                        publisher="E2E fixture publisher",
                        language="en",
                        publication_timestamp=datetime.now(timezone.utc)
                        - timedelta(minutes=i),
                        content_hash=f"{i:064x}",
                        permission_status="discovery_only",
                        processing_status="discovered",
                        localities=["Whitefield"],
                        category="water",
                        review_status="unreviewed",
                    )
                )
        for name, command, cwd in [
            (
                "backend",
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "app.main:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "8001",
                ],
                ROOT,
            ),
            (
                "frontend",
                [
                    node,
                    "node_modules/next/dist/bin/next",
                    "start",
                    "--hostname",
                    "127.0.0.1",
                    "--port",
                    "3001",
                ],
                ROOT / "admin-dashboard",
            ),
        ]:
            stream = (log_dir / (name + ".log")).open("w", encoding="utf-8")
            logs.append(stream)
            processes.append(
                subprocess.Popen(
                    command, cwd=cwd, env=env, stdout=stream, stderr=subprocess.STDOUT
                )
            )
        wait_ready(
            "http://127.0.0.1:8001/api/v1/discovery/health",
            processes,
            {"X-Newsroom-Key": env["NEWSROOM_API_KEY"]},
        )
        wait_ready("http://127.0.0.1:3001/api/newsroom/health", processes)
        result = subprocess.run(
            [node, "node_modules/@playwright/test/cli.js", "test"],
            cwd=ROOT / "admin-dashboard",
            env=env,
            timeout=180,
        )
        if result.returncode:
            raise SystemExit(result.returncode)
    finally:
        for process in reversed(processes):
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)
        for stream in logs:
            stream.close()
        engine.dispose()
        with root_engine.begin() as conn:
            conn.exec_driver_sql('DROP SCHEMA "' + schema + '" CASCADE')
        root_engine.dispose()
        print("Disposed isolated browser-test schema and stopped test servers.")


if __name__ == "__main__":
    main()
