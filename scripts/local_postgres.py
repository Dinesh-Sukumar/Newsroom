"""Create an isolated loopback-only PostgreSQL cluster for this workspace."""

from pathlib import Path
import os
import secrets
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BIN = Path(os.environ.get("POSTGRES_BIN", r"C:\Program Files\PostgreSQL\18\bin"))
DATA = ROOT / ".runtime" / "postgres"
ENV = ROOT / ".env"


def run(*args: str) -> None:
    subprocess.run(list(args), check=True, timeout=60)


def main() -> None:
    DATA.parent.mkdir(exist_ok=True)
    if not (DATA / "PG_VERSION").exists():
        if ENV.exists():
            raise SystemExit(
                "Existing .env found. Configure DATABASE_URL manually before initializing a new cluster."
            )
        password = secrets.token_urlsafe(32)
        fd, name = tempfile.mkstemp(prefix="news-pg-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(password)
            run(
                str(BIN / "initdb.exe"),
                "-D",
                str(DATA),
                "-U",
                "news",
                "--pwfile",
                name,
                "--auth=scram-sha-256",
                "--encoding=UTF8",
                "--locale=C",
            )
        finally:
            Path(name).unlink(missing_ok=True)
        ENV.write_text(
            "ENVIRONMENT=development\n"
            f"DATABASE_URL=postgresql+psycopg://news:{password}@127.0.0.1:55432/news\n"
            "CORS_ORIGINS=http://127.0.0.1:3000,http://localhost:3000\n"
            f"NEWSROOM_API_KEY={secrets.token_urlsafe(40)}\n"
            "COLLECTION_ENABLED=true\n",
            encoding="utf-8",
        )
    # Always synchronize the dashboard credential. It is safe to overwrite
    # because this file is generated exclusively for the local workspace.
    (ROOT / "admin-dashboard" / ".env.local").write_text(
        "BACKEND_URL=http://127.0.0.1:8000\n"
        "DASHBOARD_ALLOWED_ORIGINS=http://127.0.0.1:3000,http://localhost:3000\n"
        + next(
            line
            for line in ENV.read_text().splitlines()
            if line.startswith("NEWSROOM_API_KEY=")
        )
        + "\n",
        encoding="utf-8",
    )
    status = subprocess.run(
        [str(BIN / "pg_ctl.exe"), "-D", str(DATA), "status"], capture_output=True
    )
    if status.returncode:
        run(
            str(BIN / "pg_ctl.exe"),
            "-D",
            str(DATA),
            "-l",
            str(DATA.parent / "postgres.log"),
            "-o",
            "-h 127.0.0.1 -p 55432",
            "-w",
            "start",
        )
    from dotenv import dotenv_values
    import psycopg

    url = dotenv_values(ENV)["DATABASE_URL"].replace(
        "postgresql+psycopg://", "postgresql://"
    )
    with psycopg.connect(url.rsplit("/", 1)[0] + "/postgres", autocommit=True) as conn:
        if not conn.execute(
            "SELECT 1 FROM pg_database WHERE datname='news'"
        ).fetchone():
            conn.execute("CREATE DATABASE news")
    print(
        "Workspace PostgreSQL ready at 127.0.0.1:55432. Credentials saved locally, not printed."
    )


if __name__ == "__main__":
    main()
