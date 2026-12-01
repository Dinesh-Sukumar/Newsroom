"""Register and validate operator-supplied government sources."""

from __future__ import annotations

import asyncio
from urllib.parse import urlsplit

import feedparser
from sqlalchemy import select

from app.collectors.safe_http import fetch
from app.database.models import Source, SourcePermission
from app.database.session import SessionLocal
from app.processors.deduplicator import canonical_url


RSS_URLS = (
    "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3",
    "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=20",
    "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=8&Regid=20",
    "https://pib.gov.in/RssMain.aspx?ModId=10&Lang=1&Regid=20",
    "https://pib.gov.in/RssMain.aspx?ModId=10&Lang=8&Regid=20",
    "https://pib.gov.in/RssMain.aspx?ModId=18&Lang=1&Regid=3",
    "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=1",
    "https://pib.gov.in/RssMain.aspx?ModId=10&Lang=1&Regid=1",
    "https://pib.gov.in/RssMain.aspx?ModId=8&Lang=1&Regid=3",
    "https://pib.gov.in/RssMain.aspx?ModId=8&Lang=1&Regid=20",
    "https://pib.gov.in/RssMain.aspx?ModId=8&Lang=8&Regid=20",
    "https://cap-sources.s3.amazonaws.com/in-imd-en/rss.xml",
    "https://www.sebi.gov.in/sebirss.xml",
    "https://wm.incometaxindia.gov.in/press-release-rss-feed/-/asset_publisher/bxhj/rss",
    "https://wm.incometaxindia.gov.in/circular-rss-feed/-/asset_publisher/bxhj/rss",
    "https://wm.incometaxindia.gov.in/notification-rss-feed/-/asset_publisher/bxhj/rss",
    "https://wm.incometaxindia.gov.in/rss-tenders",
    "https://wm.incometaxindia.gov.in/karnataka-goa-tender-rss-feed/-/asset_publisher/bxhj/rss",
    "https://wm.incometaxindia.gov.in/miscellaneous-communications-rss-feed/-/asset_publisher/bxhj/rss",
    "https://wm.incometaxindia.gov.in/recruitment-notices-rss-feed/-/asset_publisher/bxhj/rss",
    "https://wm.incometaxindia.gov.in/recruitment-rules-rss-feed/-/asset_publisher/bxhj/rss",
    "https://rbi.org.in/pressreleases_rss.xml",
    "https://rbi.org.in/notifications_rss.xml",
    "https://rbi.org.in/speeches_rss.xml",
    "https://rbi.org.in/tenders_rss.xml",
    "https://rbi.org.in/Publication_rss.xml",
    "https://beeindia.gov.in/rss.xml",
    "https://sachet.ndma.gov.in/cap_public_website/rss/rss_india.xml",
    "https://sachet.ndma.gov.in/cap_public_website/rss/rss_karnataka.xml",
)

WEBSITE_URLS = (
    "https://gba.karnataka.gov.in/",
    "https://bengaluruurban.nic.in/",
    "https://bcp.karnataka.gov.in/",
    "https://btp.gov.in/",
    "https://bescom.karnataka.gov.in/",
    "https://bwssb.karnataka.gov.in/",
    "https://english.bmrc.co.in/",
    "https://mybmtc.karnataka.gov.in/",
    "https://bda.karnataka.gov.in/",
    "https://www.ksndmc.org/",
    "https://dipr.karnataka.gov.in/",
    "https://ksfes.karnataka.gov.in/",
    "https://hfwcom.karnataka.gov.in/",
    "https://schooleducation.karnataka.gov.in/",
    "https://ksp.karnataka.gov.in/",
    "https://kride.in/",
    "https://swr.indianrailways.gov.in/",
)


def source_name(url: str, kind: str) -> str:
    host = (urlsplit(url).hostname or "official-government").removeprefix("www.")
    return f"Government {kind} · {host}"


def find_source(db, url: str):
    key = canonical_url(url)
    for source in db.scalars(select(Source)):
        for value in (source.rss_url, source.website_url, source.api_endpoint):
            if value and canonical_url(value) == key:
                return source
    return None


async def validate_feed(url: str) -> tuple[str, str]:
    try:
        response = await fetch(
            url,
            {"User-Agent": "Citydesk/1.0", "Accept": "application/rss+xml, application/atom+xml, application/xml"},
            timeout=20,
            max_bytes=2_000_000,
        )
        if response.status != 200:
            return "feed_unavailable", f"HTTP {response.status}"
        parsed = feedparser.parse(response.body)
        if not parsed.get("version"):
            return "invalid_feed_xml", "Response was not a recognized RSS or Atom document"
        return "approved_feed", f"Validated XML feed ({len(parsed.entries)} entries observed)"
    except Exception as exc:
        return "validation_failed", type(exc).__name__


async def register() -> dict[str, int]:
    feed_results = {url: await validate_feed(url) for url in RSS_URLS}
    created = updated = active = failed = 0
    with SessionLocal.begin() as db:
        for url in RSS_URLS:
            status, note = feed_results[url]
            source = find_source(db, url)
            if source is None:
                source = Source(
                    name=source_name(url, "RSS"),
                    source_type="rss",
                    rss_url=url,
                    adapter="rss",
                    language="en",
                    coverage="Karnataka / Bengaluru Urban where applicable",
                    registry_category="government_rss",
                    configured_method="rss",
                    validation_status=status,
                    permission_note=f"Operator-supplied official government feed. {note} Metadata-only collection.",
                    directory_reference="Operator-supplied government RSS list",
                    poll_interval_seconds=1800,
                    priority=20,
                    active=status == "approved_feed",
                )
                db.add(source)
                db.flush()
                created += 1
            else:
                source.rss_url = url
                source.registry_category = "government_rss"
                source.configured_method = "rss"
                source.validation_status = status
                source.permission_note = f"Operator-supplied official government feed. {note} Metadata-only collection."
                if status == "approved_feed":
                    source.active = True
                else:
                    source.active = False
                updated += 1
            permission = db.scalar(select(SourcePermission).where(SourcePermission.source_id == source.id))
            if permission is None:
                permission = SourcePermission(source_id=source.id)
                db.add(permission)
            permission.status = "approved"
            permission.discovery_only = True
            permission.full_text_storage = False
            permission.commercial_use = False
            permission.media_use = False
            if status == "approved_feed":
                active += 1
            else:
                failed += 1
        for url in WEBSITE_URLS:
            source = find_source(db, url)
            note = "Website registered; RSS/API discovery and permitted scraping review are pending."
            if source is None:
                source = Source(
                    name=source_name(url, "website"),
                    source_type="government",
                    website_url=url,
                    adapter="website",
                    language="en",
                    coverage="Karnataka / Bengaluru Urban where applicable",
                    registry_category="government_website",
                    configured_method="website",
                    validation_status="website_review_pending",
                    permission_note=note,
                    directory_reference="Operator-supplied government website list",
                    poll_interval_seconds=3600,
                    priority=30,
                    active=False,
                )
                db.add(source)
                db.flush()
                created += 1
            else:
                source.registry_category = "government_website"
                source.configured_method = "website"
                source.validation_status = "website_review_pending"
                source.permission_note = note
                source.active = False
                updated += 1
            permission = db.scalar(select(SourcePermission).where(SourcePermission.source_id == source.id))
            if permission is None:
                db.add(SourcePermission(source_id=source.id, status="pending_review"))
    return {"rss": len(RSS_URLS), "websites": len(WEBSITE_URLS), "created": created, "updated": updated, "active_feeds": active, "failed_feeds": failed}


if __name__ == "__main__":
    print(asyncio.run(register()))
