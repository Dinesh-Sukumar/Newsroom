"""Register the operator-supplied Bengaluru RSS feeds.

The operator has identified these URLs as approved newsroom discovery feeds.
Google News entries are retained as registered candidates, but remain disabled
when the provider's robots policy rejects automated collection.
"""

from __future__ import annotations

from urllib.parse import urlsplit

from sqlalchemy import select

from app.database.models import Source, SourcePermission
from app.database.session import SessionLocal
from app.processors.deduplicator import canonical_url


FEEDS: tuple[tuple[str, str, str], ...] = (
    ("Indian Express Bangalore RSS", "https://indianexpress.com/section/cities/bangalore/feed/", "en"),
    ("Times of India Bangalore RSS", "https://timesofindia.indiatimes.com/rssfeeds/-2128833038.cms", "en"),
    ("The Hindu Bangalore RSS", "https://www.thehindu.com/news/cities/bangalore/feeder/default.rss", "en"),
    ("New Indian Express Bengaluru RSS", "https://www.newindianexpress.com/Cities/Bengaluru/rssfeed/?id=182&getXmlFeed=true", "en"),
    ("Citizen Matters RSS", "https://citizenmatters.in/feed", "en"),
    ("PIB Karnataka RSS", "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=1", "en"),
    ("PIB India RSS", "https://pib.gov.in/RssMain.aspx?ModId=10&Lang=1&Regid=1", "en"),
    ("Google News Bengaluru RSS", "https://news.google.com/rss/search?q=Bengaluru+when:1d&hl=en-IN&gl=IN&ceid=IN:en", "en"),
    ("Google News Whitefield RSS", "https://news.google.com/rss/search?q=Whitefield+Bengaluru+when:1d&hl=en-IN&gl=IN&ceid=IN:en", "en"),
    ("Google News Yelahanka RSS", "https://news.google.com/rss/search?q=Yelahanka+Bengaluru+when:1d&hl=en-IN&gl=IN&ceid=IN:en", "en"),
    ("Google News Electronic City RSS", "https://news.google.com/rss/search?q=Electronic+City+Bengaluru+when:1d&hl=en-IN&gl=IN&ceid=IN:en", "en"),
    ("Google News Jayanagar RSS", "https://news.google.com/rss/search?q=Jayanagar+Bengaluru+when:1d&hl=en-IN&gl=IN&ceid=IN:en", "en"),
    ("Google News Koramangala RSS", "https://news.google.com/rss/search?q=Koramangala+Bengaluru+when:1d&hl=en-IN&gl=IN&ceid=IN:en", "en"),
    ("Google News Indiranagar RSS", "https://news.google.com/rss/search?q=Indiranagar+Bengaluru+when:1d&hl=en-IN&gl=IN&ceid=IN:en", "en"),
    ("Google News Hebbal RSS", "https://news.google.com/rss/search?q=Hebbal+Bengaluru+when:1d&hl=en-IN&gl=IN&ceid=IN:en", "en"),
    ("Google News KR Puram RSS", "https://news.google.com/rss/search?q=KR+Puram+Bengaluru+when:1d&hl=en-IN&gl=IN&ceid=IN:en", "en"),
    ("Google News Marathahalli RSS", "https://news.google.com/rss/search?q=Marathahalli+Bengaluru+when:1d&hl=en-IN&gl=IN&ceid=IN:en", "en"),
    ("Google News Mahadevapura RSS", "https://news.google.com/rss/search?q=Mahadevapura+Bengaluru+when:1d&hl=en-IN&gl=IN&ceid=IN:en", "en"),
    ("Google News Bellandur RSS", "https://news.google.com/rss/search?q=Bellandur+Bengaluru+when:1d&hl=en-IN&gl=IN&ceid=IN:en", "en"),
    ("Google News HSR Layout RSS", "https://news.google.com/rss/search?q=HSR+Layout+Bengaluru+when:1d&hl=en-IN&gl=IN&ceid=IN:en", "en"),
    ("Google News JP Nagar RSS", "https://news.google.com/rss/search?q=JP+Nagar+Bengaluru+when:1d&hl=en-IN&gl=IN&ceid=IN:en", "en"),
    ("Google News Banashankari RSS", "https://news.google.com/rss/search?q=Banashankari+Bengaluru+when:1d&hl=en-IN&gl=IN&ceid=IN:en", "en"),
    ("Google News Rajajinagar RSS", "https://news.google.com/rss/search?q=Rajajinagar+Bengaluru+when:1d&hl=en-IN&gl=IN&ceid=IN:en", "en"),
    ("Google News Kengeri RSS", "https://news.google.com/rss/search?q=Kengeri+Bengaluru+when:1d&hl=en-IN&gl=IN&ceid=IN:en", "en"),
    ("Google News Peenya RSS", "https://news.google.com/rss/search?q=Peenya+Bengaluru+when:1d&hl=en-IN&gl=IN&ceid=IN:en", "en"),
    ("Google News BTM Layout RSS", "https://news.google.com/rss/search?q=BTM+Layout+Bengaluru+when:1d&hl=en-IN&gl=IN&ceid=IN:en", "en"),
    ("Google News Shivajinagar RSS", "https://news.google.com/rss/search?q=Shivajinagar+Bengaluru+when:1d&hl=en-IN&gl=IN&ceid=IN:en", "en"),
    ("Google News Bengaluru Kannada RSS", "https://news.google.com/rss/search?q=Bengaluru+when:1d&hl=kn-IN&gl=IN&ceid=IN:kn", "kn"),
    ("Google News Whitefield Kannada RSS", "https://news.google.com/rss/search?q=Whitefield+Bengaluru+when:1d&hl=kn-IN&gl=IN&ceid=IN:kn", "kn"),
    ("Google News Yelahanka Kannada RSS", "https://news.google.com/rss/search?q=Yelahanka+Bengaluru+when:1d&hl=kn-IN&gl=IN&ceid=IN:kn", "kn"),
    ("Google News Electronic City Kannada RSS", "https://news.google.com/rss/search?q=Electronic+City+Bengaluru+when:1d&hl=kn-IN&gl=IN&ceid=IN:kn", "kn"),
    ("Google News Jayanagar Kannada RSS", "https://news.google.com/rss/search?q=Jayanagar+Bengaluru+when:1d&hl=kn-IN&gl=IN&ceid=IN:kn", "kn"),
    ("Google News Koramangala Kannada RSS", "https://news.google.com/rss/search?q=Koramangala+Bengaluru+when:1d&hl=kn-IN&gl=IN&ceid=IN:kn", "kn"),
    ("Google News Indiranagar Kannada RSS", "https://news.google.com/rss/search?q=Indiranagar+Bengaluru+when:1d&hl=kn-IN&gl=IN&ceid=IN:kn", "kn"),
    ("Google News Hebbal Kannada RSS", "https://news.google.com/rss/search?q=Hebbal+Bengaluru+when:1d&hl=kn-IN&gl=IN&ceid=IN:kn", "kn"),
    ("Google News KR Puram Kannada RSS", "https://news.google.com/rss/search?q=KR+Puram+Bengaluru+when:1d&hl=kn-IN&gl=IN&ceid=IN:kn", "kn"),
    ("Google News Marathahalli Kannada RSS", "https://news.google.com/rss/search?q=Marathahalli+Bengaluru+when:1d&hl=kn-IN&gl=IN&ceid=IN:kn", "kn"),
    ("Google News Mahadevapura Kannada RSS", "https://news.google.com/rss/search?q=Mahadevapura+Bengaluru+when:1d&hl=kn-IN&gl=IN&ceid=IN:kn", "kn"),
    ("Google News Bellandur Kannada RSS", "https://news.google.com/rss/search?q=Bellandur+Bengaluru+when:1d&hl=kn-IN&gl=IN&ceid=IN:kn", "kn"),
    ("Google News HSR Layout Kannada RSS", "https://news.google.com/rss/search?q=HSR+Layout+Bengaluru+when:1d&hl=kn-IN&gl=IN&ceid=IN:kn", "kn"),
    ("Google News JP Nagar Kannada RSS", "https://news.google.com/rss/search?q=JP+Nagar+Bengaluru+when:1d&hl=kn-IN&gl=IN&ceid=IN:kn", "kn"),
    ("Google News Banashankari Kannada RSS", "https://news.google.com/rss/search?q=Banashankari+Bengaluru+when:1d&hl=kn-IN&gl=IN&ceid=IN:kn", "kn"),
    ("Google News Rajajinagar Kannada RSS", "https://news.google.com/rss/search?q=Rajajinagar+Bengaluru+when:1d&hl=kn-IN&gl=IN&ceid=IN:kn", "kn"),
    ("Google News Kengeri Kannada RSS", "https://news.google.com/rss/search?q=Kengeri+Bengaluru+when:1d&hl=kn-IN&gl=IN&ceid=IN:kn", "kn"),
    ("Google News Peenya Kannada RSS", "https://news.google.com/rss/search?q=Peenya+Bengaluru+when:1d&hl=kn-IN&gl=IN&ceid=IN:kn", "kn"),
    ("Google News BTM Layout Kannada RSS", "https://news.google.com/rss/search?q=BTM+Layout+Bengaluru+when:1d&hl=kn-IN&gl=IN&ceid=IN:kn", "kn"),
    ("Google News Shivajinagar Kannada RSS", "https://news.google.com/rss/search?q=Shivajinagar+Bengaluru+when:1d&hl=kn-IN&gl=IN&ceid=IN:kn", "kn"),
)


def register() -> tuple[int, int, int]:
    created = updated = google_blocked = 0
    with SessionLocal.begin() as db:
        for name, url, language in FEEDS:
            key = canonical_url(url)
            source = next(
                (
                    row
                    for row in db.scalars(select(Source))
                    if any(canonical_url(value) == key for value in (row.rss_url, row.website_url, row.api_endpoint) if value)
                ),
                None,
            )
            is_google = urlsplit(url).hostname == "news.google.com"
            note = (
                "Operator-supplied approved RSS feed; metadata-only collection."
                if not is_google
                else "Operator-supplied feed retained, but automated collection is disabled by provider robots policy."
            )
            if source is None:
                source = Source(
                    name=name,
                    source_type="rss",
                    rss_url=url,
                    adapter="rss",
                    active=not is_google,
                    language=language,
                    coverage="Bengaluru Urban district",
                    registry_category="approved_rss",
                    configured_method="rss",
                    validation_status="robots_blocked" if is_google else "approved_feed",
                    permission_note=note,
                    directory_reference="Operator-supplied approved RSS list",
                    poll_interval_seconds=1800,
                    priority=80,
                )
                db.add(source)
                db.flush()
                created += 1
            else:
                source.rss_url = url
                source.adapter = "rss"
                source.source_type = "rss"
                source.language = language
                source.registry_category = "approved_rss"
                source.configured_method = "rss"
                source.validation_status = "robots_blocked" if is_google else "approved_feed"
                source.permission_note = note
                if not is_google:
                    source.active = True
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
            if is_google:
                source.active = False
                google_blocked += 1
    return created, updated, google_blocked


if __name__ == "__main__":
    print({"feeds": len(FEEDS), "created_updated_blocked": register()})
