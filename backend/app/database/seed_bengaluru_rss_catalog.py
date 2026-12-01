"""Register discovered Bengaluru RSS channels without granting collection rights.

Every entry is disabled and pending review. A public RSS endpoint does not
grant commercial collection or republication rights.
"""

from sqlalchemy import select

from app.database.models import Source, SourcePermission
from app.database.session import SessionLocal


CATALOG = [
    {
        "name": "The Hindu · Bengaluru",
        "rss_url": "https://www.thehindu.com/news/cities/bangalore/feeder/default.rss",
        "website_url": "https://www.thehindu.com/news/cities/bangalore/",
        "language": "en",
        "policy_url": "https://www.thehindu.com/terms/",
    },
    {
        "name": "The Indian Express · Bengaluru",
        "rss_url": "https://indianexpress.com/section/cities/bangalore/feed/",
        "website_url": "https://indianexpress.com/section/cities/bangalore/",
        "language": "en",
        "policy_url": "https://indianexpress.com/terms-and-conditions/",
    },
    {
        "name": "The New Indian Express · Bengaluru",
        "rss_url": "https://www.newindianexpress.com/Cities/Bengaluru/rssfeed/?id=182&getXmlFeed=true",
        "website_url": "https://www.newindianexpress.com/cities/bengaluru/",
        "language": "en",
        "policy_url": "https://www.newindianexpress.com/terms-and-conditions",
    },
    {
        "name": "Times of India · Bengaluru",
        "rss_url": "https://timesofindia.indiatimes.com/rssfeeds/-2128833038.cms",
        "website_url": "https://timesofindia.indiatimes.com/city/bengaluru",
        "language": "en",
        "policy_url": "https://timesofindia.indiatimes.com/termsandcondition.cms",
    },
    {
        "name": "Citizen Matters · Bengaluru",
        "rss_url": "https://citizenmatters.in/feed/",
        "website_url": "https://citizenmatters.in/",
        "language": "en",
        "policy_url": "https://citizenmatters.in/",
    },
    {
        "name": "Oneindia Kannada · Bengaluru",
        "rss_url": "https://kannada.oneindia.com/rss/feeds/kannada-bengaluru-fb.xml",
        "website_url": "https://kannada.oneindia.com/news/bengaluru/",
        "language": "kn",
        "policy_url": "https://www.oneindia.com/terms-and-conditions.html",
    },
    {
        "name": "TV9 Kannada · Bengaluru",
        "rss_url": "https://tv9kannada.com/feed",
        "website_url": "https://tv9kannada.com/karnataka/bengaluru",
        "language": "kn",
        "policy_url": "https://www.tv9network.com/terms-conditions/",
    },
    {
        "name": "Praja · Bengaluru community",
        "rss_url": "https://praja.in/en/rss.xml",
        "website_url": "https://praja.in/",
        "language": "en",
        "policy_url": "https://praja.in/",
    },
    {
        "name": "Churumuri · Bengaluru community",
        "rss_url": "https://churumuri.blog/feed/",
        "website_url": "https://churumuri.blog/",
        "language": "en",
        "policy_url": "https://churumuri.blog/",
    },
    {
        "name": "Life and Times in Bangalore · community",
        "rss_url": "https://lifeandtimesinbangalore.wordpress.com/feed/",
        "website_url": "https://lifeandtimesinbangalore.wordpress.com/",
        "language": "en",
        "policy_url": "https://wordpress.com/tos/",
    },
    {
        "name": "Bevarahani · Bengaluru Rural",
        "rss_url": "https://bevarahani.com/rss/category/BENGALURU-RURAL",
        "website_url": "https://bevarahani.com/",
        "language": "kn",
        "policy_url": "https://bevarahani.com/",
    },
]


def seed() -> int:
    added = 0
    with SessionLocal.begin() as db:
        for entry in CATALOG:
            if db.scalar(select(Source.id).where(Source.rss_url == entry["rss_url"])):
                continue
            source = Source(
                **entry,
                source_type="rss",
                adapter="rss",
                active=False,
                coverage="Bengaluru Urban district",
                poll_interval_seconds=1800,
                priority=100,
                permission_note=(
                    "Public RSS endpoint discovered for Bengaluru coverage. Disabled pending "
                    "written commercial collection permission and robots-policy review. "
                    "Metadata-only storage is intended; no publisher content or media is permitted."
                ),
            )
            db.add(source)
            db.flush()
            db.add(
                SourcePermission(
                    source_id=source.id,
                    status="pending_review",
                    discovery_only=True,
                    full_text_storage=False,
                    commercial_use=False,
                    media_use=False,
                )
            )
            added += 1
    return added


if __name__ == "__main__":
    print(f"Registered {seed()} pending-review RSS sources; none were activated.")
