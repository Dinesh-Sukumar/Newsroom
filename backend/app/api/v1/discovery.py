"""Authenticated local newsroom endpoints backed by PostgreSQL."""

from __future__ import annotations
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import UUID
import secrets
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy import select, func, or_, text
from sqlalchemy.orm import Session
from app.core.config import settings
from app.database.session import SessionLocal
from app.database.models import (
    PartnerOnboardingTarget,
    RawNews,
    Source,
    SourceDirectoryEntry,
    SourceFetchLog,
    SourcePermission,
    SourceDocument,
)
from app.connectors.registry import bot_name, CONNECTOR_BOTS
from app.collectors.discovery import collect_due
from app.processors.coverage import AREAS


def database():
    with SessionLocal() as db:
        yield db


def authorize(x_newsroom_key: str | None = Header(default=None)):
    if (
        not settings.newsroom_api_key
        or not x_newsroom_key
        or not secrets.compare_digest(x_newsroom_key, settings.newsroom_api_key)
    ):
        raise HTTPException(401, "Newsroom access is not configured or key is invalid")


router = APIRouter(prefix="/api/v1/discovery", dependencies=[Depends(authorize)])


def source_json(s, p, total=0):
    return dict(
        id=str(s.id),
        name=s.name,
        url=s.api_endpoint or s.rss_url or s.website_url,
        source_type=s.source_type,
        adapter=s.adapter,
        bot=bot_name(s),
        registry_category=s.registry_category,
        configured_method=s.configured_method,
        validation_status=s.validation_status,
        directory_reference=s.directory_reference,
        registry_source_id=s.registry_source_id,
        registry_owner=s.registry_owner,
        registry_beat=s.registry_beat,
        registry_coverage=s.registry_coverage,
        collection_method=s.collection_method,
        recommended_frequency=s.recommended_frequency,
        permission_class=s.permission_class,
        reliability_tier=s.reliability_tier,
        editor_assignment=s.editor_assignment,
        intended_usage=s.intended_usage,
        sensitivity_notes=s.sensitivity_notes,
        language=s.language,
        coverage=s.coverage,
        enabled=s.active,
        permission_status=p.status if p else "pending_review",
        permission_note=s.permission_note,
        policy_url=s.policy_url,
        health_status=s.health_status,
        last_success_at=s.last_success_at,
        next_scheduled_at=s.next_scheduled_at,
        last_error=s.last_error,
        consecutive_failures=s.consecutive_failures,
        poll_interval_seconds=s.poll_interval_seconds,
        report_count=total,
    )


def report_json(r, s):
    return dict(
        id=str(r.id),
        headline=r.headline,
        source_id=str(s.id),
        source_name=s.name,
        publisher=r.publisher,
        source_type=s.source_type,
        url=r.original_url,
        canonical_url=r.canonical_url,
        published_at=r.publication_timestamp,
        provider_seen_at=r.provider_seen_at,
        collected_at=r.collected_at,
        language=r.language,
        localities=r.localities,
        category=r.category,
        permission_status=r.permission_status,
        processing_status=r.processing_status,
        review_status=r.review_status,
        review_note=r.review_note,
        reviewed_at=r.reviewed_at,
        content_hash=r.content_hash,
        attribution="Data from the GDELT Project" if s.adapter == "gdelt" else s.name,
    )


@router.get("/health")
def health(db: Session = Depends(database)):
    db.execute(text("SELECT 1"))
    return {
        "status": "ok",
        "storage": "PostgreSQL",
        "collection_enabled": settings.collection_enabled,
    }


@router.get("/sources")
def sources(db: Session = Depends(database)):
    rows = db.execute(
        select(Source, SourcePermission)
        .outerjoin(SourcePermission, SourcePermission.source_id == Source.id)
        .order_by(Source.name)
    ).all()
    counts = dict(
        db.execute(select(RawNews.source_id, func.count()).group_by(RawNews.source_id)).all()
    )
    return [source_json(s, p, counts.get(s.id, 0)) for s, p in rows]


@router.get("/directory-status")
def directory_status(db: Session = Depends(database)):
    """Return import evidence for the supplied source-directory document.

    Directory records deliberately remain visible even where multiple document
    entries resolve to the same candidate source.  That makes the original
    document traceable without treating a candidate URL as an approved feed.
    """
    total = db.scalar(select(func.count()).select_from(SourceDirectoryEntry)) or 0
    mapped = db.scalar(
        select(func.count()).select_from(SourceDirectoryEntry).where(
            SourceDirectoryEntry.source_id.is_not(None)
        )
    ) or 0
    by_category = db.execute(
        select(SourceDirectoryEntry.category, func.count())
        .group_by(SourceDirectoryEntry.category)
        .order_by(SourceDirectoryEntry.category)
    ).all()
    by_validation = db.execute(
        select(Source.validation_status, func.count())
        .join(SourceDirectoryEntry, SourceDirectoryEntry.source_id == Source.id)
        .group_by(Source.validation_status)
        .order_by(Source.validation_status)
    ).all()
    return {
        "directory_name": "Bengaluru_News_Source_Directory",
        "entries": total,
        "mapped_entries": mapped,
        "unmapped_entries": total - mapped,
        "candidate_sources": db.scalar(select(func.count()).select_from(Source)) or 0,
        "partner_targets": db.scalar(
            select(func.coalesce(func.sum(PartnerOnboardingTarget.requested_slots), 0))
        ) or 0,
        "partner_target_groups": db.scalar(
            select(func.count()).select_from(PartnerOnboardingTarget)
        ) or 0,
        "by_category": [{"name": name, "count": count} for name, count in by_category],
        "by_validation": [{"name": name, "count": count} for name, count in by_validation],
    }


@router.get("/directory-entries")
def directory_entries(
    category: str | None = Query(None, max_length=64),
    q: str = Query("", max_length=200),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    db: Session = Depends(database),
):
    """Page through the exact candidate links imported from the Word directory."""
    where = []
    if category:
        where.append(SourceDirectoryEntry.category == category)
    if q:
        needle = f"%{q}%"
        where.append(or_(SourceDirectoryEntry.name.ilike(needle), SourceDirectoryEntry.url.ilike(needle)))
    total = db.scalar(select(func.count()).select_from(SourceDirectoryEntry).where(*where)) or 0
    rows = db.execute(
        select(SourceDirectoryEntry, Source)
        .outerjoin(Source, Source.id == SourceDirectoryEntry.source_id)
        .where(*where)
        .order_by(SourceDirectoryEntry.entry_number)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {
        "items": [
            {
                "entry_number": entry.entry_number,
                "name": entry.name,
                "url": entry.url,
                "category": entry.category,
                "coverage": entry.coverage,
                "match_reason": entry.match_reason,
                "source_id": str(entry.source_id) if entry.source_id else None,
                "validation_status": source.validation_status if source else "unmapped",
                "active": source.active if source else False,
                "permission_status": permission.status if (source and (permission := db.scalar(select(SourcePermission).where(SourcePermission.source_id == source.id)))) else "pending_review",
            }
            for entry, source in rows
        ],
        "count": total,
        "page": page,
        "page_size": page_size,
    }


class SourceCreate(BaseModel):
    name: str = Field(min_length=3, max_length=200)
    url: HttpUrl
    language: Literal["en", "kn", "und"] = "en"
    permission_note: str = Field(default="", max_length=2000)
    policy_url: HttpUrl | None = None
    registry_category: str = Field(default="general", max_length=64)


@router.post("/sources", status_code=201)
def create_source(body: SourceCreate, db: Session = Depends(database)):
    source = Source(
        name=body.name,
        rss_url=str(body.url),
        source_type="rss",
        adapter="rss",
        active=False,
        language=body.language,
        registry_category=body.registry_category,
        configured_method="rss",
        validation_status="pending_network_review",
        permission_note=body.permission_note,
        policy_url=str(body.policy_url) if body.policy_url else None,
    )
    db.add(source)
    db.flush()
    permission = SourcePermission(source_id=source.id, status="pending_review")
    db.add(permission)
    db.commit()
    return source_json(source, permission)


class SourceChange(BaseModel):
    enabled: bool
    poll_interval_seconds: int = Field(default=1800, ge=300, le=86400)


@router.patch("/sources/{source_id}")
def update_source(source_id: UUID, body: SourceChange, db: Session = Depends(database)):
    source = db.get(Source, source_id)
    if not source:
        raise HTTPException(404, "Source not found")
    permission = db.scalar(select(SourcePermission).where(SourcePermission.source_id == source_id))
    if body.enabled and (not permission or permission.status != "approved"):
        raise HTTPException(
            409, "Collection permission must be approved before activating this source"
        )
    source.active = body.enabled
    source.poll_interval_seconds = body.poll_interval_seconds
    db.commit()
    return source_json(source, permission)


@router.get("/coverage")
def coverage(db: Session = Depends(database)):
    rows = db.execute(select(RawNews.localities)).scalars().all()
    counts = {}
    for names in rows:
        for name in names:
            counts[name] = counts.get(name, 0) + 1
    return {
        "scope": "Bengaluru Urban district",
        "classification": "Editorial keyword hints, not verified incident boundaries",
        "areas": [
            {
                "area": zone,
                "localities": [{"name": name, "reports": counts.get(name, 0)} for name in names],
            }
            for zone, names in AREAS.items()
        ],
    }


@router.get("/stats")
def stats(db: Session = Depends(database)):
    publisher_rows = db.execute(
        select(RawNews.publisher, func.count())
        .group_by(RawNews.publisher)
        .order_by(func.count().desc(), RawNews.publisher)
    ).all()
    report_rows = db.execute(
        select(RawNews.headline, RawNews.publisher, RawNews.original_url)
        .order_by(RawNews.collected_at.desc())
        .limit(100)
    ).all()
    pending_rows = db.execute(
        select(RawNews.headline, RawNews.publisher, RawNews.original_url)
        .where(RawNews.review_status == "unreviewed")
        .order_by(RawNews.collected_at.desc())
        .limit(100)
    ).all()
    return dict(
        reports=db.scalar(select(func.count()).select_from(RawNews)),
        sources=db.scalar(select(func.count()).select_from(Source)),
        active_sources=db.scalar(
            select(func.count()).select_from(Source).where(Source.active.is_(True))
        ),
        publishers=db.scalar(select(func.count(func.distinct(RawNews.publisher)))),
        pending_review=db.scalar(
            select(func.count()).select_from(RawNews).where(RawNews.review_status == "unreviewed")
        ),
        last_collection=db.scalar(select(func.max(SourceFetchLog.finished_at))),
        last_success=db.scalar(select(func.max(Source.last_success_at))),
        by_category=[
            {"name": name, "count": count}
            for name, count in db.execute(
                select(RawNews.category, func.count()).group_by(RawNews.category)
            )
        ],
        publisher_breakdown=[{"name": name, "count": count} for name, count in publisher_rows],
        recent_reports=[
            {"headline": headline, "publisher": publisher, "url": url}
            for headline, publisher, url in report_rows
        ],
        pending_reports=[
            {"headline": headline, "publisher": publisher, "url": url}
            for headline, publisher, url in pending_rows
        ],
    )


def conditions(q, source_id, locality, language, category, review, days, date_from, date_to):
    result = []
    if q:
        result.append(
            or_(RawNews.headline.ilike("%" + q + "%"), RawNews.publisher.ilike("%" + q + "%"))
        )
    if source_id:
        result.append(RawNews.source_id == source_id)
    if locality:
        result.append(RawNews.localities.contains([locality]))
    if language:
        result.append(RawNews.language == language)
    if category:
        result.append(RawNews.category == category)
    if review:
        result.append(RawNews.review_status == review)
    date = func.coalesce(
        RawNews.publication_timestamp, RawNews.provider_seen_at, RawNews.collected_at
    )
    if days:
        result.append(date >= datetime.now(timezone.utc) - timedelta(days=days))
    if date_from:
        result.append(date >= date_from)
    if date_to:
        result.append(date <= date_to)
    return result


@router.get("/reports")
def reports(
    q: str = Query("", max_length=200),
    source_id: UUID | None = None,
    locality: str | None = None,
    language: str | None = None,
    category: str | None = None,
    review: str | None = None,
    days: int | None = Query(None, ge=1, le=3650),
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    sort: Literal["newest", "oldest", "collected"] = "newest",
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(database),
):
    where = conditions(q, source_id, locality, language, category, review, days, date_from, date_to)
    count = db.scalar(select(func.count()).select_from(RawNews).where(*where))
    date = func.coalesce(
        RawNews.publication_timestamp, RawNews.provider_seen_at, RawNews.collected_at
    )
    order = (
        RawNews.collected_at.desc()
        if sort == "collected"
        else date.asc()
        if sort == "oldest"
        else date.desc()
    )
    rows = db.execute(
        select(RawNews, Source)
        .join(Source)
        .where(*where)
        .order_by(order, RawNews.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {
        "items": [report_json(r, s) for r, s in rows],
        "count": count,
        "page": page,
        "page_size": page_size,
    }


class Review(BaseModel):
    status: Literal["unreviewed", "shortlisted", "dismissed"]
    note: str = Field(default="", max_length=4000)


@router.patch("/reports/{report_id}/review")
def review_report(report_id: UUID, body: Review, db: Session = Depends(database)):
    report = db.scalar(select(RawNews).where(RawNews.id == report_id).with_for_update())
    if not report:
        raise HTTPException(404, "Report not found")
    report.review_status = body.status
    report.review_note = body.note
    report.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    return report_json(report, db.get(Source, report.source_id))


@router.get("/history")
def history(db: Session = Depends(database)):
    return [
        dict(
            id=str(log.id),
            source_name=name,
            status=log.status,
            discovered=log.discovered,
            stored=log.stored,
            error=log.error,
            started_at=log.started_at,
            finished_at=log.finished_at,
        )
        for log, name in db.execute(
            select(SourceFetchLog, Source.name)
            .join(Source)
            .order_by(SourceFetchLog.started_at.desc())
            .limit(100)
        )
    ]


@router.post("/collect")
async def collect():
    return {"results": await collect_due()}


@router.get("/documents")
def documents(
    source_id: UUID | None = Query(default=None),
    status: str | None = Query(default=None),
    db: Session = Depends(database),
):
    """List durable tender/agenda links discovered by connector bots."""
    query = select(SourceDocument, Source).join(Source, Source.id == SourceDocument.source_id)
    if source_id:
        query = query.where(SourceDocument.source_id == source_id)
    if status:
        query = query.where(SourceDocument.status == status)
    rows = db.execute(query.order_by(SourceDocument.discovered_at.desc()).limit(500)).all()
    return [
        {
            "id": str(document.id), "source_id": str(source.id), "source_name": source.name,
            "title": document.title, "url": document.canonical_url,
            "document_type": document.document_type, "status": document.status,
            "permission_status": document.permission_status, "content_hash": document.content_hash,
            "size_bytes": document.size_bytes, "discovered_at": document.discovered_at,
            "fetched_at": document.fetched_at, "error": document.error,
        }
        for document, source in rows
    ]


@router.get("/connector-bots")
def connector_bots():
    return [{"name": name, "description": description} for name, description in CONNECTOR_BOTS.items()]
