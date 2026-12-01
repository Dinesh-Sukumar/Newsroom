"""RSS and Atom parsing through the bounded, destination-pinned HTTPS transport."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urljoin

import feedparser

from app.collectors.safe_http import fetch, resolve_public
from app.processors.deduplicator import canonical_url

MAX_FEED_BYTES = 2_000_000
USER_AGENT = "HyperlocalNewsEngine/0.1"


class CollectionError(RuntimeError):
    """A classified collection failure, without credentials or source body in logs."""


@dataclass(frozen=True)
class FeedItem:
    external_id: str
    original_url: str | None
    canonical_url: str | None
    headline: str
    description: str | None
    published_at: datetime | None
    content_hash: str
    attachments: tuple[str, ...] = ()


@dataclass(frozen=True)
class FeedResult:
    status_code: int
    etag: str | None
    last_modified: str | None
    items: tuple[FeedItem, ...]


def _validate_public_url(url: str) -> None:
    resolve_public(url)


def canonicalize_url(url: str | None, base_url: str) -> str | None:
    return canonical_url(urljoin(base_url, url)) if url else None


class RSSCollector:
    async def collect(
        self,
        url: str,
        *,
        etag: str | None = None,
        last_modified: str | None = None,
        timeout_seconds: float = 15.0,
    ) -> FeedResult:
        headers = {
            "User-Agent": USER_AGENT,
            "Accept": "application/rss+xml, application/atom+xml, application/xml",
        }
        if etag:
            headers["If-None-Match"] = etag
        if last_modified:
            headers["If-Modified-Since"] = last_modified
        try:
            response = await fetch(url, headers, timeout_seconds, MAX_FEED_BYTES)
        except (OSError, ValueError, TimeoutError) as exc:
            raise CollectionError("Feed transport rejected or failed") from exc
        current_etag = response.headers.get("etag", etag)
        modified = response.headers.get("last-modified", last_modified)
        if response.status == 304:
            return FeedResult(304, current_etag, modified, ())
        if response.status != 200:
            raise CollectionError(f"Feed returned HTTP {response.status}")
        parsed = feedparser.parse(response.body)
        if not parsed.get("version"):
            raise CollectionError("Response is not a supported feed")
        items: list[FeedItem] = []
        for entry in parsed.entries[:1000]:
            headline = str(entry.get("title", "")).strip()[:512]
            link = str(entry.get("link", "")).strip() or None
            if not headline:
                continue
            raw_date = entry.get("published_parsed") or entry.get("updated_parsed")
            try:
                published = datetime(*raw_date[:6], tzinfo=timezone.utc) if raw_date else None
            except (ValueError, TypeError):
                published = None
            identity = str(entry.get("id") or link or headline)
            attachment_candidates = [
                str(value.get("href", "")) for value in entry.get("links", []) if value.get("href")
            ]
            attachment_candidates += re.findall(
                r"https?://[^\"'\s<>]+\.(?:pdf|docx?|xlsx?)(?:\?[^\"'\s<>]+)?",
                str(entry.get("summary", "")) + " " + str(entry.get("description", "")),
                flags=re.IGNORECASE,
            )
            if link and link.casefold().split("?", 1)[0].endswith((".pdf", ".doc", ".docx", ".xls", ".xlsx")):
                attachment_candidates.append(link)
            attachments = tuple(dict.fromkeys(
                canonicalize_url(value, url) for value in attachment_candidates
                if "pdf" in value.casefold() or value.casefold().split("?", 1)[0].endswith((".doc", ".docx", ".xls", ".xlsx"))
            ))
            items.append(
                FeedItem(
                    identity,
                    link,
                    canonicalize_url(link, url),
                    headline,
                    str(entry.get("summary", "")).strip() or None,
                    published,
                    hashlib.sha256((headline + "\n" + (link or "")).encode()).hexdigest(),
                    attachments,
                )
            )
        return FeedResult(response.status, current_etag, modified, tuple(items))
