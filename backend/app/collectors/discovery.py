"""Metadata-only discovery. No article scraping, media downloads or auto-publication."""

from __future__ import annotations
import asyncio
import hashlib
import json
import logging
from urllib.robotparser import RobotFileParser
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse
from uuid import uuid4
from sqlalchemy import select, text, or_
from sqlalchemy.dialects.postgresql import insert
from app.collectors.safe_http import fetch, UnsafeURL
from app.collectors.rss.collector import RSSCollector
from app.database.session import SessionLocal, engine
from app.database.models import Source, SourcePermission, SourceFetchLog, RawNews, OutboxEvent, SourceDocument
from app.connectors.website import discover_website
from app.processors.coverage import locality_matches, relevant, categorize
from app.processors.deduplicator import canonical_url

log = logging.getLogger(__name__)


def utcnow():
    return datetime.now(timezone.utc)


def parse_date(value):
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


async def retrieve(source: Source) -> tuple[list[dict], dict]:
    url = source.api_endpoint or source.rss_url
    if source.adapter == "gdelt":
        response = await fetch(url, {"User-Agent": "Citydesk/1.0"}, timeout=40, max_bytes=2_000_000)
        if response.status == 429:
            raise RuntimeError(
                "Provider rate limited the request (HTTP 429); next retry in 30 minutes"
            )
        if response.status != 200:
            raise RuntimeError(f"Provider returned HTTP {response.status}")
        try:
            data = json.loads(response.body)
        except ValueError as exc:
            raise RuntimeError("Provider did not return valid JSON") from exc
        if not isinstance(data, dict) or not isinstance(data.get("articles"), list):
            raise RuntimeError("Provider response is missing the articles list")
        items = []
        for item in data["articles"][:250]:
            url = canonical_url(item.get("url"))
            title = str(item.get("title", "")).strip()
            if not url or not title or not relevant(title):
                continue
            language = {"english": "en", "kannada": "kn"}.get(
                str(item.get("language", "")).lower(), "und"
            )
            items.append(
                dict(
                    external_id=url,
                    original_url=url,
                    canonical_url=url,
                    headline=title[:512],
                    publisher=str(item.get("domain") or urlparse(url).hostname)[:256],
                    language=language,
                    publication_timestamp=None,
                    provider_seen_at=parse_date(item.get("seendate")),
                )
            )
        return items, {}
    if source.adapter == "rss":
        items, headers, _ = await _retrieve_rss_details(source)
        return items, headers
    raise RuntimeError("Collector integration is not configured")


async def _retrieve_rss_details(source: Source) -> tuple[list[dict], dict, list[dict]]:
    """Poll an RSS feed once and return report metadata plus linked documents."""
    url = source.api_endpoint or source.rss_url
    if not url:
        raise RuntimeError("RSS source has no configured URL")
    parsed_url = urlparse(url)
    robots_url = f"{parsed_url.scheme}://{parsed_url.netloc}/robots.txt"
    robots = await fetch(robots_url, {"User-Agent": "Citydesk/1.0"}, timeout=15, max_bytes=512000)
    if robots.status == 200:
        policy = RobotFileParser()
        policy.parse(robots.body.decode(errors="replace").splitlines())
        if not policy.can_fetch("Citydesk", url):
            raise RuntimeError("Collection blocked by provider robots policy")
    elif robots.status != 404:
        raise RuntimeError(f"Could not validate robots policy (HTTP {robots.status})")
    result = await RSSCollector().collect(url, etag=source.etag, last_modified=source.last_modified, timeout_seconds=source.timeout_seconds)
    items = []
    for item in result.items:
        if not item.canonical_url or not relevant(item.headline):
            continue
        items.append(dict(
            external_id=item.external_id[:1024], original_url=item.original_url,
            canonical_url=item.canonical_url, headline=item.headline, publisher=source.name,
            language=("kn" if any("\u0c80" <= c <= "\u0cff" for c in item.headline) else "hi" if any("\u0900" <= c <= "\u097f" for c in item.headline) else source.language),
            publication_timestamp=item.published_at, provider_seen_at=None,
        ))
    documents = []
    for item in result.items:
        for attachment in item.attachments:
            documents.append({
                "url": attachment, "title": item.headline[:512],
                "document_type": "tender" if any(word in item.headline.casefold() for word in ("tender", "rfp", "eoi")) else "notice",
            })
    return items, dict(etag=result.etag, last_modified=result.last_modified), documents


async def retrieve_extended(source: Source) -> tuple[list[dict], dict, list[dict]]:
    """Route non-RSS sources through their connector bot.

    ``retrieve`` remains a two-value API for existing integrations and tests;
    this extension carries discovered tender/agenda links to the durable store.
    """
    if source.adapter in {"website", "government", "tender", "cap"} or source.configured_method in {"website", "scrape", "tender"}:
        target = source.website_url or source.api_endpoint or source.rss_url
        if not target:
            raise RuntimeError("Connector source has no configured URL")
        items, documents = await discover_website(target, timeout_seconds=source.timeout_seconds)
        return items, {}, [doc.__dict__ for doc in documents]
    if source.adapter == "rss":
        return await _retrieve_rss_details(source)
    items, headers = await retrieve(source)
    return items, headers, []


async def collect_one(source_id) -> dict:
    # One DB session lock covers the network fetch; released even on process termination.
    with engine.connect() as lock_conn:
        key = int(source_id.int % (2**63 - 1))
        if not lock_conn.scalar(text("SELECT pg_try_advisory_lock(:key)"), {"key": key}):
            return {"status": "busy", "stored": 0}
        try:
            with SessionLocal() as db:
                source = db.get(Source, source_id)
                permission = db.scalar(
                    select(SourcePermission).where(SourcePermission.source_id == source_id)
                )
                if (
                    not source
                    or not source.active
                    or not permission
                    or permission.status != "approved"
                ):
                    return {"status": "permission_denied", "stored": 0}
                now = utcnow()
                stale_runs = list(
                    db.scalars(
                        select(SourceFetchLog).where(
                            SourceFetchLog.source_id == source_id,
                            SourceFetchLog.status == "running",
                            SourceFetchLog.started_at < now - timedelta(minutes=5),
                        )
                    )
                )
                if stale_runs:
                    for stale in stale_runs:
                        stale.status = "interrupted"
                        stale.error = "Recovered abandoned collection after worker restart"
                        stale.finished_at = now
                    source.next_scheduled_at = now
                    source.last_error = "Recovered abandoned collection; retrying"
                    db.commit()
                if source.next_scheduled_at and source.next_scheduled_at > now:
                    return {"status": "not_due", "stored": 0}
                # Persist a cooldown before network access so a crash cannot cause request storms.
                source.next_scheduled_at = now + timedelta(
                    seconds=max(300, source.poll_interval_seconds)
                )
                run = SourceFetchLog(source_id=source.id, status="running", started_at=now)
                db.add(run)
                db.commit()
                try:
                    items, headers, documents = await retrieve_extended(source)
                    # Recheck permission after network I/O so disabling a source takes effect immediately.
                    db.refresh(source, with_for_update=True)
                    db.refresh(permission, with_for_update=True)
                    if not source.active or permission.status != "approved":
                        run.status = "permission_denied"
                        run.finished_at = utcnow()
                        db.commit()
                        return {"status": "permission_denied", "stored": 0}
                    stored = 0
                    for item in items:
                        report_id = uuid4()
                        statement = (
                            insert(RawNews)
                            .values(
                                id=report_id,
                                source_id=source.id,
                                **item,
                                content_hash=hashlib.sha256(
                                    item["headline"].casefold().encode()
                                ).hexdigest(),
                                permission_status="discovery_only",
                                processing_status="discovered",
                                localities=locality_matches(item["headline"]),
                                category=categorize(item["headline"]),
                                review_status="unreviewed",
                            )
                            .on_conflict_do_nothing()
                            .returning(RawNews.id)
                        )
                        if db.scalar(statement):
                            stored += 1
                            db.add(
                                OutboxEvent(
                                    event_type="raw_news.discovered",
                                    aggregate_id=report_id,
                                    payload={
                                        "raw_news_id": str(report_id),
                                        "source_id": str(source.id),
                                    },
                                )
                            )
                    for document in documents:
                        existing = db.scalar(
                            select(SourceDocument).where(
                                SourceDocument.source_id == source.id,
                                SourceDocument.canonical_url == document["url"],
                            )
                        )
                        if existing:
                            existing.title = document["title"]
                            existing.document_type = document["document_type"]
                            continue
                        db.add(SourceDocument(
                            source_id=source.id,
                            canonical_url=document["url"],
                            title=document["title"],
                            document_type=document["document_type"],
                            status="discovered",
                            permission_status="discovery_only",
                        ))
                    source.last_success_at = utcnow()
                    source.health_status = "healthy"
                    source.last_error = None
                    source.consecutive_failures = 0
                    for name, value in headers.items():
                        setattr(source, name, value)
                    run.status = "success"
                    run.discovered = len(items)
                    run.stored = stored
                    run.finished_at = utcnow()
                    db.commit()
                    return {"status": "success", "discovered": len(items), "stored": stored}
                except asyncio.CancelledError:
                    db.rollback()
                    run = db.get(SourceFetchLog, run.id)
                    run.status = "interrupted"
                    run.error = "Collection interrupted during shutdown"
                    run.finished_at = utcnow()
                    db.commit()
                    raise
                except Exception as exc:
                    db.rollback()
                    source = db.get(Source, source_id)
                    run = db.get(SourceFetchLog, run.id)
                    source.consecutive_failures += 1
                    source.health_status = "error"
                    message = (
                        str(exc)
                        if isinstance(exc, (RuntimeError, UnsafeURL))
                        else type(exc).__name__
                    )
                    delay_seconds = min(
                        21600,
                        max(1800, source.poll_interval_seconds)
                        * 2 ** min(source.consecutive_failures - 1, 4),
                    )
                    if "rate limited" in message.casefold():
                        message = f"Provider rate limited the request (HTTP 429); next retry in {delay_seconds // 60} minutes"
                    source.last_error = message[:500]
                    source.next_scheduled_at = utcnow() + timedelta(seconds=delay_seconds)
                    run.status = "failed"
                    run.error = source.last_error
                    run.finished_at = utcnow()
                    db.commit()
                    log.warning(
                        "collection_failed",
                        extra={"source_id": str(source_id), "error_type": type(exc).__name__},
                    )
                    return {"status": "failed", "error": source.last_error, "stored": 0}
        finally:
            lock_conn.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": key})


async def collect_due() -> list[dict]:
    # Prevent simultaneous batch runs and enforce inter-source spacing.
    with engine.connect() as lock:
        if not lock.scalar(text("SELECT pg_try_advisory_lock(745012)")):
            return [{"status": "busy"}]
        try:
            with SessionLocal() as db:
                ids = list(
                    db.scalars(
                        select(Source.id)
                        .join(SourcePermission, SourcePermission.source_id == Source.id)
                        .where(
                            Source.active.is_(True),
                            SourcePermission.status == "approved",
                            or_(
                                Source.next_scheduled_at.is_(None),
                                Source.next_scheduled_at <= utcnow(),
                                select(SourceFetchLog.id)
                                .where(
                                    SourceFetchLog.source_id == Source.id,
                                    SourceFetchLog.status == "running",
                                    SourceFetchLog.started_at < utcnow() - timedelta(minutes=5),
                                )
                                .exists(),
                            ),
                        )
                        .order_by(Source.priority)
                    )
                )
            results = []
            for i, source_id in enumerate(ids):
                if i:
                    await asyncio.sleep(6)
                results.append({"source_id": str(source_id), **(await collect_one(source_id))})
            return results
        finally:
            lock.execute(text("SELECT pg_advisory_unlock(745012)"))


async def scheduler():
    while True:
        try:
            await collect_due()
        except Exception:
            log.exception("discovery_scheduler_failed")
        await asyncio.sleep(60)
