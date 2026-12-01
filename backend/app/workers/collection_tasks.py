
"""Celery tasks for continuous, persistent source polling."""

from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.database.models import Source, SourceFetchLog, SourceDocument, SourcePermission
from app.database.session import SessionLocal
from app.collectors.discovery import collect_due, collect_one
from app.collectors.safe_http import fetch
from app.orchestration.celery_app import celery_app


@celery_app.task(
    bind=True,
    name="app.workers.collection_tasks.poll_approved_sources",
    autoretry_for=(ConnectionError, TimeoutError),
    retry_backoff=True,
    retry_backoff_max=900,
    max_retries=5,
)
def poll_approved_sources(self) -> dict:
    """Poll every approved source that is due, using the DB advisory lock."""
    results = asyncio.run(collect_due())
    return {"finished_at": datetime.now(timezone.utc).isoformat(), "results": results}


@celery_app.task(
    bind=True,
    name="app.workers.collection_tasks.collect_source",
    autoretry_for=(ConnectionError, TimeoutError),
    retry_backoff=True,
    retry_backoff_max=1800,
    max_retries=5,
)
def collect_source(self, source_id: str) -> dict:
    """Collect one source; useful for manual fetch and targeted recovery."""
    from uuid import UUID

    return asyncio.run(collect_one(UUID(source_id)))


async def _download_document(document_id: str) -> dict:
    from uuid import UUID
    with SessionLocal.begin() as db:
        document = db.get(SourceDocument, UUID(document_id))
        if not document:
            return {"status": "not_found"}
        permission = db.scalar(select(SourcePermission).where(SourcePermission.source_id == document.source_id))
        if not permission or permission.status != "approved" or not permission.full_text_storage:
            document.status = "blocked"
            document.permission_status = "discovery_only"
            document.error = "Download requires approved full-text storage permission"
            return {"status": "permission_denied"}
        url = document.canonical_url
    response = await fetch(url, {"User-Agent": "Citydesk/1.0"}, timeout=30, max_bytes=10_000_000)
    with SessionLocal.begin() as db:
        document = db.get(SourceDocument, UUID(document_id))
        if response.status != 200:
            document.status = "failed"
            document.error = f"Provider returned HTTP {response.status}"
            return {"status": "failed", "http_status": response.status}
        digest = hashlib.sha256(response.body).hexdigest()
        root = Path(__file__).resolve().parents[3] / ".runtime" / "source_documents" / str(document.source_id)
        root.mkdir(parents=True, exist_ok=True)
        path = root / digest
        path.write_bytes(response.body)
        document.status = "downloaded"
        document.permission_status = "approved"
        document.content_hash = digest
        document.storage_path = str(path)
        document.size_bytes = len(response.body)
        document.fetched_at = datetime.now(timezone.utc)
        document.error = None
        return {"status": "downloaded", "size_bytes": len(response.body)}


@celery_app.task(
    bind=True,
    name="app.workers.collection_tasks.download_source_document",
    autoretry_for=(ConnectionError, TimeoutError),
    retry_backoff=True,
    max_retries=3,
)
def download_source_document(self, document_id: str) -> dict:
    """Download a discovered tender/agenda only after explicit rights approval."""
    return asyncio.run(_download_document(document_id))


@celery_app.task(name="app.workers.collection_tasks.refresh_source_health")
def refresh_source_health() -> dict:
    """Classify source health from durable collection history, never memory."""
    now = datetime.now(timezone.utc)
    changed = 0
    with SessionLocal.begin() as db:
        sources = list(db.scalars(select(Source)))
        for source in sources:
            latest = db.scalar(
                select(SourceFetchLog)
                .where(SourceFetchLog.source_id == source.id)
                .order_by(SourceFetchLog.started_at.desc())
                .limit(1)
            )
            if not source.active and source.validation_status in {"feed_unavailable", "discontinued"}:
                status = "discontinued"
            elif not source.active:
                status = "active"
            elif source.consecutive_failures >= 5:
                status = "failed"
            elif source.consecutive_failures >= 2:
                status = "degraded"
            elif not source.last_success_at:
                status = "active"
            elif source.last_success_at < now - timedelta(days=2):
                status = "stale"
            elif latest and latest.status == "success":
                status = "healthy"
            else:
                status = "active"
            if source.health_status != status:
                source.health_status = status
                changed += 1
    return {"checked": len(sources), "changed": changed}
