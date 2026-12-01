from datetime import datetime, timezone
from contextlib import asynccontextmanager
import asyncio
from enum import Enum
from typing import Optional
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, HttpUrl
from app.core.config import settings
from app.api.v1.discovery import router as discovery_router
from app.collectors.discovery import scheduler


class EditorialStatus(str, Enum):
    review_required = "review_required"
    approved = "approved"
    rejected = "rejected"


class Source(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    name: str
    url: HttpUrl
    source_type: str = "rss"
    locality: Optional[str] = None
    enabled: bool = False
    permissions_status: str = "pending_review"


class SourceInput(BaseModel):
    name: str
    url: HttpUrl
    source_type: str = "rss"
    locality: Optional[str] = None


class SubmissionInput(BaseModel):
    headline: str = Field(min_length=8, max_length=180)
    details: str = Field(min_length=20, max_length=5000)
    locality: str
    contact: Optional[str] = None
    consent: bool


class Article(BaseModel):
    id: str = Field(default_factory=lambda: f"news_{uuid4().hex[:12]}")
    headline: str
    summary: str
    content: str
    city: str = "Bengaluru"
    zone: Optional[str] = None
    locality: Optional[str] = None
    category: str = "community"
    language: str = "en"
    priority: str = "routine"
    verification_status: str = "unverified"
    editorial_status: EditorialStatus = EditorialStatus.review_required
    publication_status: str = "unpublished"
    source_references: list[str] = Field(default_factory=list)
    published_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    version: int = 1


class DecisionInput(BaseModel):
    reason: Optional[str] = None


@asynccontextmanager
async def lifespan(application: FastAPI):
    if settings.environment != "development":
        raise RuntimeError(
            "Release blocked: persistent repositories and authenticated administration are not integrated"
        )
    task = (
        asyncio.create_task(scheduler())
        if settings.collection_enabled and not settings.celery_enabled
        else None
    )
    try:
        yield
    finally:
        if task:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass


app = FastAPI(
    title="Bengaluru Hyperlocal News Engine",
    version="0.1.0",
    description="Development API; production release is blocked",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(discovery_router)
sources: dict[str, Source] = {}
articles: dict[str, Article] = {}


@app.get("/api/v1/health")
def health():
    return {"status": "ok", "service": "news-engine", "storage": "in-memory-demo"}


@app.get("/api/v1/news")
def list_news(
    locality: Optional[str] = None,
    category: Optional[str] = None,
    limit: int = Query(50, ge=1, le=100),
):
    results = [a for a in articles.values() if a.publication_status == "published"]
    if locality:
        results = [a for a in results if (a.locality or "").casefold() == locality.casefold()]
    if category:
        results = [a for a in results if a.category == category]
    return {
        "items": sorted(results, key=lambda a: a.published_at or a.created_at, reverse=True)[
            :limit
        ],
        "count": len(results),
    }


@app.get("/api/v1/news/breaking")
def breaking_news():
    return [
        a
        for a in articles.values()
        if a.publication_status == "published" and a.priority == "breaking"
    ]


@app.get("/api/v1/news/{article_id}")
def get_news(article_id: str):
    article = articles.get(article_id)
    if not article or article.publication_status != "published":
        raise HTTPException(404, "Published article not found")
    return article


@app.get("/api/v1/localities")
def localities():
    return [
        {
            "id": "blr_whitefield",
            "name": "Whitefield",
            "zone": "East",
            "aliases": ["White Field", "ವೈಟ್‌ಫೀಲ್ಡ್"],
        },
        {"id": "blr_koramangala", "name": "Koramangala", "zone": "South", "aliases": []},
        {"id": "blr_hsr", "name": "HSR Layout", "zone": "South", "aliases": []},
    ]


@app.get("/api/v1/sources")
def list_sources():
    return list(sources.values())


@app.post("/api/v1/sources", status_code=201)
def register_source(payload: SourceInput):
    source = Source(**payload.model_dump())
    sources[source.id] = source
    return source


@app.post("/api/v1/submissions", status_code=202)
def submit_tip(payload: SubmissionInput):
    if not payload.consent:
        raise HTTPException(422, "Consent is required to submit a report")
    article = Article(
        headline=payload.headline,
        summary=payload.details[:240],
        content=payload.details,
        locality=payload.locality,
        verification_status="unverified",
    )
    articles[article.id] = article
    return {
        "submission_id": article.id,
        "status": "received",
        "message": "Submitted for verification and editorial review",
    }


@app.get("/api/v1/editorial/queue")
def editorial_queue():
    return [a for a in articles.values() if a.editorial_status == EditorialStatus.review_required]


@app.post("/api/v1/editorial/{article_id}/approve")
def approve(article_id: str, decision: DecisionInput):
    article = articles.get(article_id)
    if not article:
        raise HTTPException(404, "Article not found")
    if not article.source_references:
        raise HTTPException(409, "Approval requires at least one supporting source reference")
    article.editorial_status = EditorialStatus.approved
    article.verification_status = "verified"
    return article


@app.post("/api/v1/editorial/{article_id}/reject")
def reject(article_id: str, decision: DecisionInput):
    article = articles.get(article_id)
    if not article:
        raise HTTPException(404, "Article not found")
    article.editorial_status = EditorialStatus.rejected
    return {"id": article_id, "status": "rejected", "reason": decision.reason}


@app.post("/api/v1/publishing/{article_id}")
def publish(article_id: str):
    article = articles.get(article_id)
    if not article:
        raise HTTPException(404, "Article not found")
    if article.editorial_status != EditorialStatus.approved:
        raise HTTPException(409, "Only approved articles can be published")
    article.publication_status = "published"
    article.published_at = datetime.now(timezone.utc)
    return article


@app.post("/api/v1/news/{article_id}/correction")
def correction(article_id: str, payload: DecisionInput):
    article = articles.get(article_id)
    if not article or article.publication_status != "published":
        raise HTTPException(404, "Published article not found")
    if not payload.reason:
        raise HTTPException(422, "Correction text is required")
    article.summary = payload.reason
    article.version += 1
    article.publication_status = "updated"
    return article
